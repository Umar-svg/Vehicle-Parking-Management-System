from datetime import datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.clock import set_clock_override, utcnow
from app.models.entities import (
    AttendantArea,
    LiveClaim,
    Notification,
    ParkingArea,
    ParkingRate,
    ParkingSlot,
    ParkingTicket,
    Reservation,
    User,
    UserRole,
    Vehicle,
    VehicleType,
)
from app.security import hash_password


def _setup_world(db: Session):
    now = utcnow()
    admin = User(
        name="Admin",
        email="admin@test.local",
        password_hash=hash_password("Password123!"),
        role=UserRole.ADMIN,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    att = User(
        name="Attendant",
        email="att@test.local",
        password_hash=hash_password("Password123!"),
        role=UserRole.ATTENDANT,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    d1 = User(
        name="Driver 1",
        email="d1@test.local",
        password_hash=hash_password("Password123!"),
        role=UserRole.DRIVER,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    d2 = User(
        name="Driver 2",
        email="d2@test.local",
        password_hash=hash_password("Password123!"),
        role=UserRole.DRIVER,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add_all([admin, att, d1, d2])
    db.flush()

    a1 = ParkingArea(name="Central", location="F-6", is_active=True, created_at=now, updated_at=now)
    a2 = ParkingArea(name="West", location="F-10", is_active=True, created_at=now, updated_at=now)
    db.add_all([a1, a2])
    db.flush()

    db.add_all(
        [
            ParkingRate(area_id=a1.area_id, hourly_rate=Decimal("100.00"), effective_at=now, created_by=admin.user_id),
            ParkingRate(area_id=a2.area_id, hourly_rate=Decimal("120.00"), effective_at=now, created_by=admin.user_id),
            AttendantArea(user_id=att.user_id, area_id=a1.area_id, assigned_at=now),
        ]
    )

    s_car1 = ParkingSlot(area_id=a1.area_id, slot_number="A-01", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
    s_car2 = ParkingSlot(area_id=a1.area_id, slot_number="A-02", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
    s_moto1 = ParkingSlot(area_id=a1.area_id, slot_number="M-01", vehicle_type=VehicleType.MOTORCYCLE, is_active=True, created_at=now, updated_at=now)
    s_inact = ParkingSlot(area_id=a1.area_id, slot_number="A-99", vehicle_type=VehicleType.CAR, is_active=False, created_at=now, updated_at=now)
    s_west = ParkingSlot(area_id=a2.area_id, slot_number="B-01", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
    db.add_all([s_car1, s_car2, s_moto1, s_inact, s_west])

    v1 = Vehicle(owner_id=d1.user_id, plate_display="ABC-123", plate_normalized="ABC123", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
    v2 = Vehicle(owner_id=d2.user_id, plate_display="XYZ-789", plate_normalized="XYZ789", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
    v_moto = Vehicle(owner_id=d1.user_id, plate_display="MTR-10", plate_normalized="MTR10", vehicle_type=VehicleType.MOTORCYCLE, is_active=True, created_at=now, updated_at=now)
    db.add_all([v1, v2, v_moto])
    db.commit()

    return {
        "admin": admin,
        "att": att,
        "d1": d1,
        "d2": d2,
        "a1": a1,
        "a2": a2,
        "s_car1": s_car1,
        "s_car2": s_car2,
        "s_moto1": s_moto1,
        "s_inact": s_inact,
        "s_west": s_west,
        "v1": v1,
        "v2": v2,
        "v_moto": v_moto,
    }


def _login(client: TestClient, email: str) -> dict[str, str]:
    r = client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
    assert r.status_code == 200
    return {"X-CSRF-Token": r.json()["csrf_token"]}


def test_tc15_tc16_tc17_reservation_lifecycle_and_authz(client: TestClient, db_session: Session):
    base = datetime(2026, 7, 1, 10, 0, 0)
    set_clock_override(base)
    w = _setup_world(db_session)

    h1 = _login(client, "d1@test.local")
    # Incompatible slot (car in motorcycle slot) -> 409 (IR-02)
    assert (
        client.post(
            "/api/reservations",
            json={"vehicle_id": w["v1"].vehicle_id, "slot_id": w["s_moto1"].slot_id},
            headers=h1,
        ).status_code
        == 409
    )
    # Inactive slot -> 409 (IR-02)
    assert (
        client.post(
            "/api/reservations",
            json={"vehicle_id": w["v1"].vehicle_id, "slot_id": w["s_inact"].slot_id},
            headers=h1,
        ).status_code
        == 409
    )

    # Valid reservation (TC-15)
    r = client.post(
        "/api/reservations",
        json={"vehicle_id": w["v1"].vehicle_id, "slot_id": w["s_car1"].slot_id},
        headers=h1,
    )
    assert r.status_code == 201
    res_data = r.json()
    assert res_data["status"] == "confirmed"
    assert res_data["reference"].startswith("RES-")
    assert res_data["remaining_seconds"] == 900

    # Same vehicle double-book blocked -> 409
    assert (
        client.post(
            "/api/reservations",
            json={"vehicle_id": w["v1"].vehicle_id, "slot_id": w["s_car2"].slot_id},
            headers=h1,
        ).status_code
        == 409
    )

    # TC-16: Another driver cannot view d1's reservation or book the claimed slot
    h2 = _login(client, "d2@test.local")
    assert client.get(f"/api/reservations/{res_data['reservation_id']}").status_code == 403
    assert (
        client.post(
            "/api/reservations",
            json={"vehicle_id": w["v2"].vehicle_id, "slot_id": w["s_car1"].slot_id},
            headers=h2,
        ).status_code
        == 409
    )

    # TC-17: Owner cancels valid reservation -> slot released
    h1 = _login(client, "d1@test.local")
    cancel = client.post(f"/api/reservations/{res_data['reservation_id']}/cancel", headers=h1)
    assert cancel.status_code == 200
    assert cancel.json()["status"] == "cancelled"

    # Second cancel rejected
    assert (
        client.post(f"/api/reservations/{res_data['reservation_id']}/cancel", headers=h1).status_code
        == 409
    )

    # Slot is now available again for d2
    h2 = _login(client, "d2@test.local")
    r2 = client.post(
        "/api/reservations",
        json={"vehicle_id": w["v2"].vehicle_id, "slot_id": w["s_car1"].slot_id},
        headers=h2,
    )
    assert r2.status_code == 201


def test_tc18_expiry_before_availability_and_dedup_notice(client: TestClient, db_session: Session):
    base = datetime(2026, 7, 1, 10, 0, 0)
    set_clock_override(base)
    w = _setup_world(db_session)

    h1 = _login(client, "d1@test.local")
    res = client.post(
        "/api/reservations",
        json={"vehicle_id": w["v1"].vehicle_id, "slot_id": w["s_car1"].slot_id},
        headers=h1,
    ).json()

    # Advance clock to exact expiry boundary (now == expires_at)
    set_clock_override(base + timedelta(minutes=15))
    grid = client.get(f"/api/areas/{w['a1'].area_id}/slots").json()
    slot_map = {s["slot_number"]: s["status"] for s in grid["slots"]}
    assert slot_map["A-01"] == "available"

    # Reservation is now marked expired; cancel is rejected
    refreshed = client.get(f"/api/reservations/{res['reservation_id']}").json()
    assert refreshed["status"] == "expired"
    assert client.post(f"/api/reservations/{res['reservation_id']}/cancel", headers=h1).status_code == 409

    # Calling availability again does not duplicate expiry notification
    client.get(f"/api/areas/{w['a1'].area_id}/slots")
    notice_count = db_session.scalar(
        select(func.count(Notification.notice_id)).where(
            Notification.event_key == f"reservation_expired:{res['reservation_id']}"
        )
    )
    assert notice_count == 1


def test_tc19_tc20_tc21_tc22_tc23_tc50_entry_tickets_and_authz(client: TestClient, db_session: Session):
    base = datetime(2026, 7, 1, 10, 0, 0)
    set_clock_override(base)
    w = _setup_world(db_session)

    # Driver 1 reserves Central A-01; Driver 2 reserves West B-01
    h1 = _login(client, "d1@test.local")
    res1 = client.post(
        "/api/reservations",
        json={"vehicle_id": w["v1"].vehicle_id, "slot_id": w["s_car1"].slot_id},
        headers=h1,
    ).json()

    h2 = _login(client, "d2@test.local")
    client.post(
        "/api/reservations",
        json={"vehicle_id": w["v2"].vehicle_id, "slot_id": w["s_west"].slot_id},
        headers=h2,
    )

    h_att = _login(client, "att@test.local")

    # TC-19: Lookup unknown plate -> can register walk-in; cannot hijack existing ABC123
    lk_new = client.get(f"/api/attendant/vehicles/lookup?plate=NEW-555&area_id={w['a1'].area_id}").json()
    assert lk_new["found"] is False
    assert lk_new["can_register_walkin"] is True

    walkin = client.post(
        "/api/attendant/vehicles/walk-in",
        json={"plate_display": "NEW-555", "vehicle_type": "car"},
        headers=h_att,
    )
    assert walkin.status_code == 201
    assert walkin.json()["owner_id"] is None

    # Walk-in cannot hijack existing ABC-123
    assert (
        client.post(
            "/api/attendant/vehicles/walk-in",
            json={"plate_display": "ABC123", "vehicle_type": "car"},
            headers=h_att,
        ).status_code
        == 409
    )

    # TC-20: Lookup XYZ-789 in Central -> other-area reservation blocks walk-in!
    lk_other = client.get(f"/api/attendant/vehicles/lookup?plate=XYZ789&area_id={w['a1'].area_id}").json()
    assert lk_other["can_check_in"] is False
    assert lk_other["other_area_reservation"] is not None
    assert (
        client.post(
            "/api/attendant/entries",
            json={"area_id": w["a1"].area_id, "vehicle_id": w["v2"].vehicle_id, "slot_id": w["s_car2"].slot_id},
            headers=h_att,
        ).status_code
        == 409
    )

    # IR-02 (TC-50): Walk-in cannot take A-01 (reserved for ABC123), inactive A-99, or moto M-01
    for bad_slot in [w["s_car1"].slot_id, w["s_inact"].slot_id, w["s_moto1"].slot_id]:
        assert (
            client.post(
                "/api/attendant/entries",
                json={"area_id": w["a1"].area_id, "vehicle_id": walkin.json()["vehicle_id"], "slot_id": bad_slot},
                headers=h_att,
            ).status_code
            == 409
        )

    # Confirm no ticket was created on failed entries (TC-22)
    assert db_session.scalar(select(func.count(ParkingTicket.ticket_id))) == 0

    # TC-21: Reserved check-in consumes RES and issues unique ticket
    lk_res = client.get(f"/api/attendant/vehicles/lookup?plate=ABC-123&area_id={w['a1'].area_id}").json()
    assert lk_res["matching_reservation"]["reservation_id"] == res1["reservation_id"]

    t1 = client.post(
        "/api/attendant/entries",
        json={"area_id": w["a1"].area_id, "vehicle_id": w["v1"].vehicle_id},
        headers=h_att,
    )
    assert t1.status_code == 201
    t1_data = t1.json()
    assert t1_data["reference"].startswith("TKT-")
    assert t1_data["slot_number"] == "A-01"
    assert t1_data["reservation_reference"] == res1["reference"]

    # Consumed reservation cannot be cancelled by driver (TC-17)
    h1 = _login(client, "d1@test.local")
    assert client.post(f"/api/reservations/{res1['reservation_id']}/cancel", headers=h1).status_code == 409

    # Walk-in check-in into A-02 -> second unique ticket (TC-22)
    h_att = _login(client, "att@test.local")
    t2 = client.post(
        "/api/attendant/entries",
        json={"area_id": w["a1"].area_id, "vehicle_id": walkin.json()["vehicle_id"], "slot_id": w["s_car2"].slot_id},
        headers=h_att,
    )
    assert t2.status_code == 201
    assert t2.json()["reference"] != t1_data["reference"]

    # TC-23 & TC-49: Attendant retrieves ticket; Driver 1 opens own ticket; Driver 2 is DENIED!
    assert client.get(f"/api/tickets/{t1_data['reference']}").status_code == 200
    _login(client, "d1@test.local")
    assert client.get(f"/api/tickets/{t1_data['reference']}").status_code == 200
    _login(client, "d2@test.local")
    assert client.get(f"/api/tickets/{t1_data['reference']}").status_code == 403
    assert client.get(f"/api/sessions/{t1_data['session_id']}").status_code == 403
