"""Real multi-threaded MySQL concurrency tests for NFR-05, TC-15, TC-21, TC-28, TC-45, TC-50."""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier

from fastapi import HTTPException
from sqlalchemy import func, select

from app.clock import utcnow
from app.models.entities import (
    AttendantArea,
    LiveClaim,
    ParkingArea,
    ParkingRate,
    ParkingSession,
    ParkingSlot,
    Payment,
    PaymentMethod,
    Reservation,
    User,
    UserRole,
    Vehicle,
    VehicleType,
)
from app.security import hash_password
from app.services import checkout_service, entry_service, inventory_service, reservation_service


def _seed_concurrent_world(TestSessionLocal):
    with TestSessionLocal() as db:
        now = utcnow()
        admin = User(name="Admin", email="admin@c.local", password_hash=hash_password("Password123!"), role=UserRole.ADMIN, is_active=True, created_at=now, updated_at=now)
        att = User(name="Att", email="att@c.local", password_hash=hash_password("Password123!"), role=UserRole.ATTENDANT, is_active=True, created_at=now, updated_at=now)
        d1 = User(name="D1", email="d1@c.local", password_hash=hash_password("Password123!"), role=UserRole.DRIVER, is_active=True, created_at=now, updated_at=now)
        d2 = User(name="D2", email="d2@c.local", password_hash=hash_password("Password123!"), role=UserRole.DRIVER, is_active=True, created_at=now, updated_at=now)
        db.add_all([admin, att, d1, d2])
        db.flush()

        area = ParkingArea(name="Race Lot", location="Center", is_active=True, created_at=now, updated_at=now)
        db.add(area)
        db.flush()
        db.add(ParkingRate(area_id=area.area_id, hourly_rate=Decimal("100.00"), effective_at=now, created_by=admin.user_id))
        db.add(AttendantArea(user_id=att.user_id, area_id=area.area_id, assigned_at=now))

        s1 = ParkingSlot(area_id=area.area_id, slot_number="R-01", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
        s2 = ParkingSlot(area_id=area.area_id, slot_number="R-02", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
        db.add_all([s1, s2])

        v1 = Vehicle(owner_id=d1.user_id, plate_display="RAC-1", plate_normalized="RAC1", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
        v2 = Vehicle(owner_id=d2.user_id, plate_display="RAC-2", plate_normalized="RAC2", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
        db.add_all([v1, v2])
        db.commit()
        return {
            "admin_id": admin.user_id,
            "att_id": att.user_id,
            "d1_id": d1.user_id,
            "d2_id": d2.user_id,
            "area_id": area.area_id,
            "s1_id": s1.slot_id,
            "s2_id": s2.slot_id,
            "v1_id": v1.vehicle_id,
            "v2_id": v2.vehicle_id,
        }


def test_tc45_concurrent_same_slot_reservations(TestSessionLocal, db_session):
    w = _seed_concurrent_world(TestSessionLocal)
    barrier = Barrier(2)

    def _attempt(driver_id: int, vehicle_id: int) -> str:
        with TestSessionLocal() as db:
            driver = db.get(User, driver_id)
            barrier.wait()
            try:
                reservation_service.create_reservation(db, driver, vehicle_id=vehicle_id, slot_id=w["s1_id"])
                return "ok"
            except HTTPException as exc:
                return f"err:{exc.status_code}"

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_attempt, w["d1_id"], w["v1_id"])
        f2 = pool.submit(_attempt, w["d2_id"], w["v2_id"])
        results = sorted([f1.result(), f2.result()])

    assert results == ["err:409", "ok"]
    with TestSessionLocal() as db:
        assert db.scalar(select(func.count(Reservation.reservation_id))) == 1
        assert db.scalar(select(func.count(LiveClaim.claim_id))) == 1


def test_tc45_concurrent_same_vehicle_two_slots(TestSessionLocal, db_session):
    w = _seed_concurrent_world(TestSessionLocal)
    barrier = Barrier(2)

    def _attempt(slot_id: int) -> str:
        with TestSessionLocal() as db:
            driver = db.get(User, w["d1_id"])
            barrier.wait()
            try:
                reservation_service.create_reservation(db, driver, vehicle_id=w["v1_id"], slot_id=slot_id)
                return "ok"
            except HTTPException as exc:
                return f"err:{exc.status_code}"

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_attempt, w["s1_id"])
        f2 = pool.submit(_attempt, w["s2_id"])
        results = sorted([f1.result(), f2.result()])

    assert results == ["err:409", "ok"]


def test_tc45_concurrent_entries_and_payments(TestSessionLocal, db_session):
    w = _seed_concurrent_world(TestSessionLocal)
    barrier = Barrier(2)

    # 1) Competing entries for the SAME slot R-01
    def _entry_attempt(vehicle_id: int) -> tuple[str, int | None]:
        with TestSessionLocal() as db:
            att = db.get(User, w["att_id"])
            barrier.wait()
            try:
                tkt = entry_service.create_entry(db, att, area_id=w["area_id"], vehicle_id=vehicle_id, slot_id=w["s1_id"])
                return ("ok", tkt.session_id)
            except HTTPException as exc:
                return (f"err:{exc.status_code}", None)

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_entry_attempt, w["v1_id"])
        f2 = pool.submit(_entry_attempt, w["v2_id"])
        res = [f1.result(), f2.result()]

    statuses = sorted([r[0] for r in res])
    assert statuses == ["err:409", "ok"]
    winning_session_id = [r[1] for r in res if r[0] == "ok"][0]
    assert winning_session_id is not None

    # 2) Checkout session, then submit 2 competing simultaneous payments -> exactly 1 succeeds!
    with TestSessionLocal() as db:
        att = db.get(User, w["att_id"])
        # Move entry_time back 1 hour so fee is PKR 100
        sess = db.get(ParkingSession, winning_session_id)
        from datetime import timedelta

        sess.entry_time = sess.entry_time - timedelta(minutes=60)
        db.commit()
        checkout_service.freeze_checkout(db, att, winning_session_id)

    pay_barrier = Barrier(2)

    def _pay_attempt(ref: str) -> str:
        with TestSessionLocal() as db:
            att = db.get(User, w["att_id"])
            pay_barrier.wait()
            try:
                checkout_service.record_payment(
                    db,
                    att,
                    winning_session_id,
                    method=PaymentMethod.SIMULATED_DIGITAL,
                    amount=Decimal("100.00"),
                    local_reference=ref,
                )
                return "ok"
            except HTTPException as exc:
                return f"err:{exc.status_code}"

    with ThreadPoolExecutor(max_workers=2) as pool:
        p1 = pool.submit(_pay_attempt, "CONC-REF-1")
        p2 = pool.submit(_pay_attempt, "CONC-REF-2")
        pay_results = sorted([p1.result(), p2.result()])

    assert pay_results == ["err:409", "ok"]
    with TestSessionLocal() as db:
        assert db.scalar(select(func.count(Payment.payment_id))) == 1
        assert db.scalar(select(func.count(LiveClaim.claim_id))) == 0


def test_tc45_race_reservation_vs_area_deactivation(TestSessionLocal, db_session):
    w = _seed_concurrent_world(TestSessionLocal)
    barrier = Barrier(2)

    def _book() -> str:
        with TestSessionLocal() as db:
            driver = db.get(User, w["d1_id"])
            barrier.wait()
            try:
                reservation_service.create_reservation(db, driver, vehicle_id=w["v1_id"], slot_id=w["s1_id"])
                return "booked"
            except HTTPException:
                return "book_blocked"

    def _deactivate() -> str:
        with TestSessionLocal() as db:
            barrier.wait()
            try:
                inventory_service.set_area_status(db, w["area_id"], is_active=False)
                return "deactivated"
            except HTTPException:
                return "deactivate_blocked"

    with ThreadPoolExecutor(max_workers=2) as pool:
        r_book = pool.submit(_book)
        r_deact = pool.submit(_deactivate)
        out = {r_book.result(), r_deact.result()}

    # Invariant: NEVER both booked AND deactivated simultaneously!
    assert out in ({"booked", "deactivate_blocked"}, {"book_blocked", "deactivated"})
