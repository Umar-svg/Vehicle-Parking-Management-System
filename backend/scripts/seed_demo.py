"""Idempotent development & demo seed script for VPMS.

Reads credentials strictly from .env (never hardcodes secrets).
Usage:
    python scripts/seed_demo.py
    python scripts/seed_demo.py --with-90min-scenario
"""
import argparse
import sys
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select

from app.clock import utcnow
from app.config import settings
from app.database import SessionLocal
from app.models.entities import (
    AttendantArea,
    ClaimType,
    LiveClaim,
    ParkingArea,
    ParkingRate,
    ParkingSession,
    ParkingSlot,
    ParkingTicket,
    SessionStatus,
    Setting,
    User,
    UserRole,
    Vehicle,
    VehicleType,
)
from app.security import hash_password, normalize_plate


def _require_configured_password(name: str, value: str) -> str:
    if not value or value.startswith("CHANGE_ME") or len(value) < 8:
        raise RuntimeError(
            f"Environment variable {name} must be configured in .env (min 8 chars, not a CHANGE_ME placeholder)."
        )
    return value


def _upsert_user(
    db, *, name: str, email: str, phone: str | None, password: str, role: UserRole
) -> User:
    email_norm = email.strip().lower()
    user = db.scalar(select(User).where(User.email == email_norm))
    if user is not None:
        return user
    now = utcnow()
    user = User(
        name=name,
        email=email_norm,
        phone=phone,
        password_hash=hash_password(password),
        role=role,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add(user)
    db.flush()
    return user


def _upsert_area(
    db, *, name: str, location: str, hourly_rate: Decimal, created_by: int
) -> tuple[ParkingArea, ParkingRate]:
    area = db.scalar(select(ParkingArea).where(ParkingArea.name == name))
    now = utcnow()
    if area is None:
        area = ParkingArea(
            name=name,
            location=location,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        db.add(area)
        db.flush()
    rate = db.scalar(
        select(ParkingRate)
        .where(ParkingRate.area_id == area.area_id)
        .order_by(ParkingRate.effective_at.desc(), ParkingRate.rate_id.desc())
    )
    if rate is None:
        rate = ParkingRate(
            area_id=area.area_id,
            hourly_rate=hourly_rate,
            effective_at=now,
            created_by=created_by,
        )
        db.add(rate)
        db.flush()
    return area, rate


def _upsert_slot(db, *, area_id: int, slot_number: str, vehicle_type: VehicleType) -> ParkingSlot:
    slot = db.scalar(
        select(ParkingSlot).where(
            ParkingSlot.area_id == area_id,
            ParkingSlot.slot_number == slot_number,
        )
    )
    if slot is not None:
        return slot
    now = utcnow()
    slot = ParkingSlot(
        area_id=area_id,
        slot_number=slot_number,
        vehicle_type=vehicle_type,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add(slot)
    db.flush()
    return slot


def _upsert_vehicle(
    db, *, owner_id: int | None, plate_display: str, vehicle_type: VehicleType
) -> Vehicle:
    norm = normalize_plate(plate_display)
    vehicle = db.scalar(select(Vehicle).where(Vehicle.plate_normalized == norm))
    if vehicle is not None:
        return vehicle
    now = utcnow()
    vehicle = Vehicle(
        owner_id=owner_id,
        plate_display=plate_display,
        plate_normalized=norm,
        vehicle_type=vehicle_type,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add(vehicle)
    db.flush()
    return vehicle


def seed(with_90min_scenario: bool = False) -> None:
    admin_pw = _require_configured_password("ADMIN_SEED_PASSWORD", settings.admin_seed_password)
    demo_pw = _require_configured_password("DEMO_SEED_PASSWORD", settings.demo_seed_password)

    with SessionLocal() as db:
        now = utcnow()
        admin = _upsert_user(
            db,
            name=settings.admin_seed_name,
            email=settings.admin_seed_email,
            phone=None,
            password=admin_pw,
            role=UserRole.ADMIN,
        )

        hold_setting = db.get(Setting, "reservation_hold_minutes")
        if hold_setting is None:
            db.add(
                Setting(
                    setting_key="reservation_hold_minutes",
                    setting_value=str(settings.default_hold_minutes),
                    updated_at=now,
                    updated_by=admin.user_id,
                )
            )

        central, central_rate = _upsert_area(
            db,
            name="Central Parking",
            location="Jinnah Avenue, Sector F-6",
            hourly_rate=Decimal("100.00"),
            created_by=admin.user_id,
        )
        west, _ = _upsert_area(
            db,
            name="West Plaza Parking",
            location="Markaz Road, Sector F-10",
            hourly_rate=Decimal("120.00"),
            created_by=admin.user_id,
        )

        central_slots = {}
        for num in ("A-01", "A-02", "A-03", "A-04"):
            central_slots[num] = _upsert_slot(
                db, area_id=central.area_id, slot_number=num, vehicle_type=VehicleType.CAR
            )
        for num in ("M-01", "M-02"):
            central_slots[num] = _upsert_slot(
                db, area_id=central.area_id, slot_number=num, vehicle_type=VehicleType.MOTORCYCLE
            )

        for num in ("B-01", "B-02", "B-03"):
            _upsert_slot(db, area_id=west.area_id, slot_number=num, vehicle_type=VehicleType.CAR)
        for num in ("BM-01", "BM-02"):
            _upsert_slot(
                db, area_id=west.area_id, slot_number=num, vehicle_type=VehicleType.MOTORCYCLE
            )

        attendant = _upsert_user(
            db,
            name="Bilal Ahmed",
            email="attendant@vpms.local",
            phone="0301-5550101",
            password=demo_pw,
            role=UserRole.ATTENDANT,
        )
        existing_assign = db.get(AttendantArea, (attendant.user_id, central.area_id))
        if existing_assign is None:
            db.add(
                AttendantArea(
                    user_id=attendant.user_id,
                    area_id=central.area_id,
                    assigned_at=now,
                )
            )

        driver1 = _upsert_user(
            db,
            name="Ayesha Khan",
            email="driver1@vpms.local",
            phone="0300-1112233",
            password=demo_pw,
            role=UserRole.DRIVER,
        )
        driver2 = _upsert_user(
            db,
            name="Usman Tariq",
            email="driver2@vpms.local",
            phone="0321-4445566",
            password=demo_pw,
            role=UserRole.DRIVER,
        )

        _upsert_vehicle(db, owner_id=driver1.user_id, plate_display="ABC-123", vehicle_type=VehicleType.CAR)
        _upsert_vehicle(db, owner_id=driver1.user_id, plate_display="MTR-404", vehicle_type=VehicleType.MOTORCYCLE)
        v_demo90 = _upsert_vehicle(
            db, owner_id=driver2.user_id, plate_display="XYZ-789", vehicle_type=VehicleType.CAR
        )

        if with_90min_scenario:
            existing_claim = db.scalar(
                select(LiveClaim).where(LiveClaim.vehicle_id == v_demo90.vehicle_id)
            )
            slot_a04 = central_slots["A-04"]
            slot_claim = db.scalar(select(LiveClaim).where(LiveClaim.slot_id == slot_a04.slot_id))
            if existing_claim is None and slot_claim is None:
                entry_ts = now - timedelta(minutes=90)
                sess = ParkingSession(
                    vehicle_id=v_demo90.vehicle_id,
                    slot_id=slot_a04.slot_id,
                    area_id=central.area_id,
                    rate_id=central_rate.rate_id,
                    reservation_id=None,
                    entry_operator_id=attendant.user_id,
                    exit_operator_id=None,
                    entry_time=entry_ts,
                    checkout_time=None,
                    hourly_rate_snapshot=central_rate.hourly_rate,
                    area_name_snapshot=central.name,
                    area_location_snapshot=central.location,
                    slot_number_snapshot=slot_a04.slot_number,
                    vehicle_plate_snapshot=v_demo90.plate_normalized,
                    vehicle_type_snapshot=v_demo90.vehicle_type,
                    status=SessionStatus.ACTIVE,
                )
                db.add(sess)
                db.flush()
                ticket = ParkingTicket(
                    session_id=sess.session_id,
                    reference=f"TKT-DEMO-{sess.session_id:04d}",
                    issued_at=entry_ts,
                )
                db.add(ticket)
                db.add(
                    LiveClaim(
                        vehicle_id=v_demo90.vehicle_id,
                        slot_id=slot_a04.slot_id,
                        area_id=central.area_id,
                        claim_type=ClaimType.SESSION,
                        reservation_id=None,
                        session_id=sess.session_id,
                        created_at=entry_ts,
                    )
                )

        db.commit()
        print("VPMS seed completed idempotently.")
        print(f"  Admin:     {admin.email}")
        print(f"  Attendant: {attendant.email} (assigned strictly to Central Parking)")
        print(f"  Drivers:   {driver1.email} (ABC-123, MTR-404), {driver2.email} (XYZ-789)")
        if with_90min_scenario:
            print("  90-min scenario: active session ready on Central Parking slot A-04 (XYZ789, PKR 100/hr).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed VPMS development/demo data.")
    parser.add_argument(
        "--with-90min-scenario",
        action="store_true",
        help="Also create an active 90-minute parking session (PKR 200 on checkout) if not already claimed.",
    )
    args = parser.parse_args()
    seed(with_90min_scenario=args.with_90min_scenario)
