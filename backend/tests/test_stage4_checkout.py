from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.clock import set_clock_override, utcnow
from app.models.entities import (
    AttendantArea,
    LiveClaim,
    ParkingArea,
    ParkingRate,
    ParkingSession,
    ParkingSlot,
    Payment,
    SessionStatus,
    User,
    UserRole,
    Vehicle,
    VehicleType,
)
from app.security import hash_password
from app.services import checkout_service


def _setup(db: Session):
    now = utcnow()
    admin = User(name="Admin", email="admin@t.local", password_hash=hash_password("Password123!"), role=UserRole.ADMIN, is_active=True, created_at=now, updated_at=now)
    att = User(name="Bilal", email="att@t.local", password_hash=hash_password("Password123!"), role=UserRole.ATTENDANT, is_active=True, created_at=now, updated_at=now)
    d1 = User(name="Ayesha", email="d1@t.local", password_hash=hash_password("Password123!"), role=UserRole.DRIVER, is_active=True, created_at=now, updated_at=now)
    d2 = User(name="Usman", email="d2@t.local", password_hash=hash_password("Password123!"), role=UserRole.DRIVER, is_active=True, created_at=now, updated_at=now)
    db.add_all([admin, att, d1, d2])
    db.flush()

    a1 = ParkingArea(name="Central", location="F-6", is_active=True, created_at=now, updated_at=now)
    db.add(a1)
    db.flush()
    db.add(ParkingRate(area_id=a1.area_id, hourly_rate=Decimal("100.00"), effective_at=now, created_by=admin.user_id))
    db.add(AttendantArea(user_id=att.user_id, area_id=a1.area_id, assigned_at=now))

    s1 = ParkingSlot(area_id=a1.area_id, slot_number="A-01", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
    s2 = ParkingSlot(area_id=a1.area_id, slot_number="A-02", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
    db.add_all([s1, s2])

    v1 = Vehicle(owner_id=d1.user_id, plate_display="ABC-123", plate_normalized="ABC123", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
    v2 = Vehicle(owner_id=d2.user_id, plate_display="XYZ-789", plate_normalized="XYZ789", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
    db.add_all([v1, v2])
    db.commit()
    return {"admin": admin, "att": att, "d1": d1, "d2": d2, "a1": a1, "s1": s1, "s2": s2, "v1": v1, "v2": v2}


def _login(client: TestClient, email: str) -> dict[str, str]:
    r = client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
    assert r.status_code == 200
    return {"X-CSRF-Token": r.json()["csrf_token"]}


def test_tc12_tc24_tc25_rate_snapshot_and_idempotent_checkout_freeze(
    client: TestClient, db_session: Session
):
    base = datetime(2026, 8, 1, 5, 0, 0)  # 10:00 AM Asia/Karachi
    set_clock_override(base)
    w = _setup(db_session)

    h_att = _login(client, "att@t.local")
    t1 = client.post(
        "/api/attendant/entries",
        json={"area_id": w["a1"].area_id, "vehicle_id": w["v1"].vehicle_id, "slot_id": w["s1"].slot_id},
        headers=h_att,
    ).json()

    # TC-12: Admin raises rate from PKR 100 to PKR 150 while v1 is parked
    set_clock_override(base + timedelta(minutes=30))
    h_admin = _login(client, "admin@t.local")
    assert (
        client.post(
            f"/api/admin/areas/{w['a1'].area_id}/rate",
            json={"hourly_rate": "150.00"},
            headers=h_admin,
        ).status_code
        == 200
    )

    # New entry v2 gets PKR 150 snapshot
    h_att = _login(client, "att@t.local")
    t2 = client.post(
        "/api/attendant/entries",
        json={"area_id": w["a1"].area_id, "vehicle_id": w["v2"].vehicle_id, "slot_id": w["s2"].slot_id},
        headers=h_att,
    ).json()
    assert Decimal(str(t2["hourly_rate_snapshot"])) == Decimal("150.00")

    # TC-25: v1 checks out at 90 minutes (5400s) -> 2 started hours * PKR 100 = PKR 200
    set_clock_override(base + timedelta(minutes=90))
    h_att = _login(client, "att@t.local")
    co1 = client.post(f"/api/sessions/{t1['session_id']}/checkout", headers=h_att)
    assert co1.status_code == 200
    co1_data = co1.json()
    assert co1_data["status"] == "awaiting_payment"
    assert co1_data["duration_seconds"] == 5400
    assert co1_data["billed_hours"] == 2
    assert Decimal(str(co1_data["fee_amount"])) == Decimal("200.00")

    # Slot A-01 MUST remain occupied while awaiting payment (FR-24 / IR-04)
    grid = client.get(f"/api/areas/{w['a1'].area_id}/slots").json()
    assert {s["slot_number"]: s["status"] for s in grid["slots"]}["A-01"] == "occupied"

    # TC-24: Advance clock +45 min and repeat checkout -> frozen checkout_time & fee UNCHANGED
    set_clock_override(base + timedelta(minutes=135))
    h_att = _login(client, "att@t.local")
    co2 = client.post(f"/api/sessions/{t1['session_id']}/checkout", headers=h_att)
    assert co2.status_code == 200
    assert co2.json()["checkout_time"] == co1_data["checkout_time"]
    assert co2.json()["duration_seconds"] == 5400
    assert Decimal(str(co2.json()["fee_amount"])) == Decimal("200.00")


@pytest.mark.parametrize(
    ("elapsed_sec", "expected_hours", "expected_fee"),
    [
        (0, 0, Decimal("0.00")),
        (1, 1, Decimal("100.00")),
        (3599, 1, Decimal("100.00")),
        (3600, 1, Decimal("100.00")),
        (3601, 2, Decimal("200.00")),
        (5400, 2, Decimal("200.00")),
    ],
)
def test_tc26_server_fee_boundaries(
    client: TestClient, db_session: Session, elapsed_sec: int, expected_hours: int, expected_fee: Decimal
):
    base = datetime(2026, 8, 2, 5, 0, 0)
    set_clock_override(base)
    w = _setup(db_session)
    h_att = _login(client, "att@t.local")

    t1 = client.post(
        "/api/attendant/entries",
        json={"area_id": w["a1"].area_id, "vehicle_id": w["v1"].vehicle_id, "slot_id": w["s1"].slot_id},
        headers=h_att,
    ).json()

    set_clock_override(base + timedelta(seconds=elapsed_sec))
    h_att = _login(client, "att@t.local")
    co = client.post(f"/api/sessions/{t1['session_id']}/checkout", headers=h_att).json()
    assert co["duration_seconds"] == elapsed_sec
    assert co["billed_hours"] == expected_hours
    assert Decimal(str(co["fee_amount"])) == expected_fee

    # For zero fee, explicit zero_fee settlement closes session and releases slot
    if expected_fee == Decimal("0.00"):
        pay = client.post(
            f"/api/sessions/{t1['session_id']}/payments",
            json={"method": "zero_fee", "amount": "0.00"},
            headers=h_att,
        )
        assert pay.status_code == 201
        assert pay.json()["payment_method"] == "zero_fee"
        assert db_session.scalar(select(func.count(LiveClaim.claim_id))) == 0


def test_tc27_tc28_tc29_tc51_tc52_payment_validation_rollback_and_receipt(
    client: TestClient, db_session: Session, monkeypatch
):
    base = datetime(2026, 8, 3, 5, 0, 0)
    set_clock_override(base)
    w = _setup(db_session)
    h_att = _login(client, "att@t.local")

    t1 = client.post(
        "/api/attendant/entries",
        json={"area_id": w["a1"].area_id, "vehicle_id": w["v1"].vehicle_id, "slot_id": w["s1"].slot_id},
        headers=h_att,
    ).json()
    t2 = client.post(
        "/api/attendant/entries",
        json={"area_id": w["a1"].area_id, "vehicle_id": w["v2"].vehicle_id, "slot_id": w["s2"].slot_id},
        headers=h_att,
    ).json()

    set_clock_override(base + timedelta(minutes=90))
    h_att = _login(client, "att@t.local")
    client.post(f"/api/sessions/{t1['session_id']}/checkout", headers=h_att)
    client.post(f"/api/sessions/{t2['session_id']}/checkout", headers=h_att)

    # TC-27: Underpayment rejected; overpayment rejected; missing digital reference rejected
    assert (
        client.post(
            f"/api/sessions/{t1['session_id']}/payments",
            json={"method": "cash", "amount": "150.00"},
            headers=h_att,
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/sessions/{t1['session_id']}/payments",
            json={"method": "cash", "amount": "250.00"},
            headers=h_att,
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/sessions/{t1['session_id']}/payments",
            json={"method": "simulated_digital", "amount": "200.00"},
            headers=h_att,
        ).status_code
        == 422
    )

    # TC-51 (IR-03): Extra card/OTP/bank fields rejected strictly
    assert (
        client.post(
            f"/api/sessions/{t1['session_id']}/payments",
            json={
                "method": "simulated_digital",
                "amount": "200.00",
                "local_reference": "DIG-001",
                "card_number": "4111111111111111",
            },
            headers=h_att,
        ).status_code
        == 422
    )

    # TC-28 (forced failure before commit): session stays awaiting_payment & slot stays occupied!
    def _boom(*args, **kwargs):
        raise RuntimeError("Simulated DB crash before commit")

    monkeypatch.setattr(checkout_service, "create_notification_dedup", _boom)
    with pytest.raises(RuntimeError):
        client.post(
            f"/api/sessions/{t1['session_id']}/payments",
            json={"method": "simulated_digital", "amount": "200.00", "local_reference": "DIG-001"},
            headers=h_att,
        )
    monkeypatch.undo()

    db_session.expire_all()
    s1_db = db_session.get(ParkingSession, t1["session_id"])
    assert s1_db is not None and s1_db.status == SessionStatus.AWAITING_PAYMENT
    assert db_session.scalar(select(Payment).where(Payment.session_id == t1["session_id"])) is None
    assert db_session.scalar(select(LiveClaim).where(LiveClaim.session_id == t1["session_id"])) is not None

    # Valid simulated digital payment commits atomically and releases slot
    pay1 = client.post(
        f"/api/sessions/{t1['session_id']}/payments",
        json={"method": "simulated_digital", "amount": "200.00", "local_reference": "DIG-001"},
        headers=h_att,
    )
    assert pay1.status_code == 201
    receipt = pay1.json()
    assert "Simulated Digital" in receipt["payment_method_label"]
    assert receipt["local_reference"] == "DIG-001"
    assert Decimal(str(receipt["amount_paid"])) == Decimal("200.00")

    # Slot A-01 is now available
    grid = client.get(f"/api/areas/{w['a1'].area_id}/slots").json()
    assert {s["slot_number"]: s["status"] for s in grid["slots"]}["A-01"] == "available"

    # TC-28 & TC-52 (IR-04): Retry payment on completed session rejected; still only 1 payment row
    assert (
        client.post(
            f"/api/sessions/{t1['session_id']}/payments",
            json={"method": "cash", "amount": "200.00"},
            headers=h_att,
        ).status_code
        == 409
    )

    # Duplicate local_reference on session 2 rejected (FR-27)
    assert (
        client.post(
            f"/api/sessions/{t2['session_id']}/payments",
            json={"method": "simulated_digital", "amount": "200.00", "local_reference": "dig-001"},
            headers=h_att,
        ).status_code
        == 409
    )

    # TC-29: Authorized driver opens receipt; another driver is DENIED
    _login(client, "d1@t.local")
    r_own = client.get(f"/api/sessions/{t1['session_id']}/receipt")
    assert r_own.status_code == 200
    assert "Simulated Digital" in r_own.json()["payment_method_label"]

    _login(client, "d2@t.local")
    assert client.get(f"/api/sessions/{t1['session_id']}/receipt").status_code == 403
