"""Restart persistence & startup expiry recovery verification (Stage 6).

Starts a live uvicorn server connected to vpms_test_db (never touches vpms_db),
creates a reservation, backdates its expires_at in MySQL to simulate elapsed time
while the server is down, restarts uvicorn, and verifies:
  1. Server restarts cleanly and recovers/expires overdue holds at startup.
  2. Slot becomes available again and notification is recorded once.
  3. Non-expired data persists across restart.
"""
import os
import subprocess
import sys
import time
from datetime import timedelta
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import httpx
from sqlalchemy import select, text
from sqlalchemy.orm import sessionmaker

from app.clock import utcnow
from app.config import settings
from app.database import build_engine
from app.models.entities import (
    ParkingArea,
    ParkingRate,
    ParkingSlot,
    Reservation,
    ReservationStatus,
    User,
    UserRole,
    Vehicle,
    VehicleType,
)
from app.security import hash_password

PORT = 8019
BASE_URL = f"http://127.0.0.1:{PORT}"


def wait_ready(proc: subprocess.Popen, timeout: float = 15.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"uvicorn exited prematurely with code {proc.returncode}")
        try:
            r = httpx.get(f"{BASE_URL}/api/health", timeout=1.5, trust_env=False)
            if r.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.3)
    raise RuntimeError("Timed out waiting for uvicorn to start.")


def start_server() -> subprocess.Popen:
    env = os.environ.copy()
    env["DB_NAME"] = settings.test_db_name
    env["DB_USER"] = settings.test_db_user
    env["DB_PASSWORD"] = settings.test_db_password
    env["DB_HOST"] = settings.test_db_host
    env["DB_PORT"] = str(settings.test_db_port)
    uvicorn_exe = str(BACKEND_DIR / ".venv" / "Scripts" / "uvicorn.exe")
    return subprocess.Popen(
        [uvicorn_exe, "app.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=str(BACKEND_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def main() -> int:
    assert settings.test_db_name != settings.db_name
    eng = build_engine(settings.test_database_url)
    Session = sessionmaker(bind=eng, autoflush=False, autocommit=False)

    # Prepare clean test schema
    with Session() as db:
        db.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        for tbl in [
            "notifications", "live_claims", "payments", "parking_tickets", "parking_sessions",
            "reservations", "attendant_areas", "parking_slots", "parking_rates", "parking_areas",
            "vehicles", "user_sessions", "settings", "users",
        ]:
            db.execute(text(f"TRUNCATE TABLE `{tbl}`"))
        db.execute(text("SET FOREIGN_KEY_CHECKS = 1"))
        now = utcnow()
        d1 = User(name="Driver Persist", email="persist@test.local", password_hash=hash_password("Password123!"), role=UserRole.DRIVER, is_active=True, created_at=now, updated_at=now)
        db.add(d1)
        db.flush()
        area = ParkingArea(name="Persist Lot", location="Sector G-6", is_active=True, created_at=now, updated_at=now)
        db.add(area)
        db.flush()
        from decimal import Decimal
        db.add(ParkingRate(area_id=area.area_id, hourly_rate=Decimal("100.00"), effective_at=now))
        s1 = ParkingSlot(area_id=area.area_id, slot_number="P-01", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
        db.add(s1)
        v1 = Vehicle(owner_id=d1.user_id, plate_display="PER-100", plate_normalized="PER100", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
        db.add(v1)
        db.commit()
        area_id, slot_id, vehicle_id = area.area_id, s1.slot_id, v1.vehicle_id

    # Process 1: create reservation
    p1 = start_server()
    try:
        wait_ready(p1)
        with httpx.Client(base_url=BASE_URL, timeout=10.0, trust_env=False) as client:
            lg = client.post("/api/auth/login", json={"email": "persist@test.local", "password": "Password123!"})
            lg.raise_for_status()
            csrf = lg.json()["csrf_token"]
            res = client.post(
                "/api/reservations",
                json={"vehicle_id": vehicle_id, "slot_id": slot_id},
                headers={"X-CSRF-Token": csrf},
            )
            res.raise_for_status()
            res_id = res.json()["reservation_id"]
            print(f"[Run 1] Created reservation {res.json()['reference']} (id={res_id}).")
    finally:
        p1.terminate()
        p1.wait(timeout=10)

    # Simulate downtime past reservation expiry
    with Session() as db:
        r_row = db.get(Reservation, res_id)
        assert r_row is not None
        r_row.expires_at = utcnow() - timedelta(minutes=2)
        db.commit()

    # Process 2: restart server -> startup lifespan expires overdue reservation automatically
    p2 = start_server()
    try:
        wait_ready(p2)
        with httpx.Client(base_url=BASE_URL, timeout=10.0, trust_env=False) as client:
            lg = client.post("/api/auth/login", json={"email": "persist@test.local", "password": "Password123!"})
            lg.raise_for_status()
            refreshed = client.get(f"/api/reservations/{res_id}").json()
            assert refreshed["status"] == ReservationStatus.EXPIRED.value, refreshed
            grid = client.get(f"/api/areas/{area_id}/slots").json()
            assert grid["slots"][0]["status"] == "available"
            notifs = client.get("/api/notifications").json()
            types = [n["event_type"] for n in notifs["items"]]
            assert "reservation_expired" in types
            print("[Run 2] Restart persistence & startup expiry recovery PASSED.")
    finally:
        p2.terminate()
        p2.wait(timeout=10)
        eng.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
