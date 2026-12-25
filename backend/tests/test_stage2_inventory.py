from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.clock import utcnow
from app.models.entities import (
    ClaimType,
    LiveClaim,
    ParkingArea,
    ParkingRate,
    ParkingSession,
    ParkingSlot,
    ParkingTicket,
    Reservation,
    ReservationStatus,
    SessionStatus,
    User,
    UserRole,
    Vehicle,
    VehicleType,
)
from app.security import hash_password


def _seed_user(db: Session, email: str, role: UserRole, name: str = "User") -> User:
    now = utcnow()
    u = User(
        name=name,
        email=email,
        password_hash=hash_password("Password123!"),
        role=role,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


def _login_csrf(client: TestClient, email: str) -> dict[str, str]:
    res = client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
    assert res.status_code == 200, res.text
    return {"X-CSRF-Token": res.json()["csrf_token"]}


def test_tc06_vehicle_plate_normalization_and_no_hijack(client: TestClient, db_session: Session):
    _seed_user(db_session, "d1@test.local", UserRole.DRIVER, "Driver One")
    _seed_user(db_session, "d2@test.local", UserRole.DRIVER, "Driver Two")

    h1 = _login_csrf(client, "d1@test.local")
    r1 = client.post(
        "/api/vehicles",
        json={"plate_display": "ABC-123", "vehicle_type": "car"},
        headers=h1,
    )
    assert r1.status_code == 201
    assert r1.json()["plate_normalized"] == "ABC123"

    # Same driver retry with ABC123 rejected
    r_dup1 = client.post(
        "/api/vehicles",
        json={"plate_display": "ABC123", "vehicle_type": "car"},
        headers=h1,
    )
    assert r_dup1.status_code == 409

    # Another driver trying "abc 123" also rejected
    h2 = _login_csrf(client, "d2@test.local")
    r_dup2 = client.post(
        "/api/vehicles",
        json={"plate_display": "abc 123", "vehicle_type": "car"},
        headers=h2,
    )
    assert r_dup2.status_code == 409


def test_tc07_vehicle_edit_and_live_block(client: TestClient, db_session: Session):
    admin = _seed_user(db_session, "admin@test.local", UserRole.ADMIN, "Admin")
    d1 = _seed_user(db_session, "d1@test.local", UserRole.DRIVER, "Driver One")
    _seed_user(db_session, "d2@test.local", UserRole.DRIVER, "Driver Two")

    h_admin = _login_csrf(client, "admin@test.local")
    area = client.post(
        "/api/admin/areas",
        json={"name": "Central", "location": "F-6", "hourly_rate": "100.00"},
        headers=h_admin,
    ).json()
    slot = client.post(
        f"/api/admin/areas/{area['area_id']}/slots",
        json={"slot_number": "A-01", "vehicle_type": "car"},
        headers=h_admin,
    ).json()

    h1 = _login_csrf(client, "d1@test.local")
    v = client.post(
        "/api/vehicles",
        json={"plate_display": "LEA-101", "vehicle_type": "car"},
        headers=h1,
    ).json()

    # Eligible edit succeeds
    upd = client.patch(
        f"/api/vehicles/{v['vehicle_id']}",
        json={"vehicle_type": "motorcycle"},
        headers=h1,
    )
    assert upd.status_code == 200
    assert upd.json()["vehicle_type"] == "motorcycle"

    # Another driver cannot edit d1's vehicle (FR-04 / NFR-03)
    h2 = _login_csrf(client, "d2@test.local")
    forbidden = client.patch(
        f"/api/vehicles/{v['vehicle_id']}",
        json={"vehicle_type": "car"},
        headers=h2,
    )
    assert forbidden.status_code == 403

    # Attach live claim (simulated active session) -> edit and deactivate blocked
    now = utcnow()
    rate_row = db_session.query(ParkingRate).filter_by(area_id=area["area_id"]).first()
    sess = ParkingSession(
        vehicle_id=v["vehicle_id"],
        slot_id=slot["slot_id"],
        area_id=area["area_id"],
        rate_id=rate_row.rate_id,
        entry_operator_id=admin.user_id,
        entry_time=now,
        hourly_rate_snapshot=Decimal("100.00"),
        area_name_snapshot="Central",
        area_location_snapshot="F-6",
        slot_number_snapshot="A-01",
        vehicle_plate_snapshot="LEA101",
        vehicle_type_snapshot=VehicleType.MOTORCYCLE,
        status=SessionStatus.ACTIVE,
    )
    db_session.add(sess)
    db_session.flush()
    db_session.add(
        LiveClaim(
            vehicle_id=v["vehicle_id"],
            slot_id=slot["slot_id"],
            area_id=area["area_id"],
            claim_type=ClaimType.SESSION,
            session_id=sess.session_id,
            created_at=now,
        )
    )
    db_session.commit()

    h1 = _login_csrf(client, "d1@test.local")
    assert (
        client.patch(
            f"/api/vehicles/{v['vehicle_id']}",
            json={"vehicle_type": "car"},
            headers=h1,
        ).status_code
        == 409
    )
    assert (
        client.post(f"/api/vehicles/{v['vehicle_id']}/deactivate", headers=h1).status_code
        == 409
    )


def test_tc08_tc09_tc10_tc11_area_and_slot_rules(client: TestClient, db_session: Session):
    admin = _seed_user(db_session, "admin@test.local", UserRole.ADMIN, "Admin")
    driver = _seed_user(db_session, "drv@test.local", UserRole.DRIVER, "Driver")

    h_admin = _login_csrf(client, "admin@test.local")

    # TC-08: Create area with valid nonnegative rate; negative rate rejected (TC-40)
    assert (
        client.post(
            "/api/admin/areas",
            json={"name": "Bad", "location": "Nowhere", "hourly_rate": "-5.00"},
            headers=h_admin,
        ).status_code
        == 422
    )
    area1 = client.post(
        "/api/admin/areas",
        json={"name": "East Lot", "location": "Blue Area", "hourly_rate": "0.00"},
        headers=h_admin,
    )
    assert area1.status_code == 201
    a1_id = area1.json()["area_id"]

    # TC-10: Add slot A-01, duplicate in same area rejected
    s1 = client.post(
        f"/api/admin/areas/{a1_id}/slots",
        json={"slot_number": "A-01", "vehicle_type": "car"},
        headers=h_admin,
    )
    assert s1.status_code == 201
    s1_id = s1.json()["slot_id"]
    assert (
        client.post(
            f"/api/admin/areas/{a1_id}/slots",
            json={"slot_number": "a-01", "vehicle_type": "car"},
            headers=h_admin,
        ).status_code
        == 409
    )

    # TC-11: Deactivate available slot -> inactive; reactivate in active area -> available
    assert (
        client.post(
            f"/api/admin/slots/{s1_id}/status", json={"is_active": False}, headers=h_admin
        ).json()["status"]
        == "inactive"
    )
    # Deactivate empty area -> hidden from driver (TC-09)
    assert (
        client.post(
            f"/api/admin/areas/{a1_id}/status", json={"is_active": False}, headers=h_admin
        ).status_code
        == 200
    )
    # Reactivating slot while parent area is inactive is BLOCKED (FR-11)
    assert (
        client.post(
            f"/api/admin/slots/{s1_id}/status", json={"is_active": True}, headers=h_admin
        ).status_code
        == 409
    )

    h_drv = _login_csrf(client, "drv@test.local")
    assert client.get("/api/areas").json() == []
    assert client.get(f"/api/areas/{a1_id}/slots").status_code == 404

    # Reactivate area & slot, then attach live claim -> deactivating slot or area BLOCKED
    h_admin = _login_csrf(client, "admin@test.local")
    assert (
        client.post(
            f"/api/admin/areas/{a1_id}/status", json={"is_active": True}, headers=h_admin
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/admin/slots/{s1_id}/status", json={"is_active": True}, headers=h_admin
        ).status_code
        == 200
    )

    now = utcnow()
    v = Vehicle(
        owner_id=driver.user_id,
        plate_display="OCC-1",
        plate_normalized="OCC1",
        vehicle_type=VehicleType.CAR,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db_session.add(v)
    db_session.flush()
    rate_row = db_session.query(ParkingRate).filter_by(area_id=a1_id).first()
    sess = ParkingSession(
        vehicle_id=v.vehicle_id,
        slot_id=s1_id,
        area_id=a1_id,
        rate_id=rate_row.rate_id,
        entry_operator_id=admin.user_id,
        entry_time=now,
        hourly_rate_snapshot=Decimal("0.00"),
        area_name_snapshot="East Lot",
        area_location_snapshot="Blue Area",
        slot_number_snapshot="A-01",
        vehicle_plate_snapshot="OCC1",
        vehicle_type_snapshot=VehicleType.CAR,
        status=SessionStatus.ACTIVE,
    )
    db_session.add(sess)
    db_session.flush()
    db_session.add(
        LiveClaim(
            vehicle_id=v.vehicle_id,
            slot_id=s1_id,
            area_id=a1_id,
            claim_type=ClaimType.SESSION,
            session_id=sess.session_id,
            created_at=now,
        )
    )
    db_session.commit()

    # Occupied slot and area deactivation blocked (TC-09 & TC-11)
    assert (
        client.post(
            f"/api/admin/slots/{s1_id}/status", json={"is_active": False}, headers=h_admin
        ).status_code
        == 409
    )
    assert (
        client.patch(
            f"/api/admin/slots/{s1_id}",
            json={"slot_number": "A-99", "vehicle_type": "car"},
            headers=h_admin,
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/admin/areas/{a1_id}/status", json={"is_active": False}, headers=h_admin
        ).status_code
        == 409
    )


def test_tc13_tc14_counts_and_search(client: TestClient, db_session: Session):
    admin = _seed_user(db_session, "admin@test.local", UserRole.ADMIN, "Admin")
    driver = _seed_user(db_session, "drv@test.local", UserRole.DRIVER, "Driver")

    h_admin = _login_csrf(client, "admin@test.local")
    a1 = client.post(
        "/api/admin/areas",
        json={"name": "Central Parking", "location": "Sector F-6", "hourly_rate": "100.00"},
        headers=h_admin,
    ).json()
    a2 = client.post(
        "/api/admin/areas",
        json={"name": "Bike Hub", "location": "Sector G-9", "hourly_rate": "50.00"},
        headers=h_admin,
    ).json()

    s_avail = client.post(
        f"/api/admin/areas/{a1['area_id']}/slots",
        json={"slot_number": "C-01", "vehicle_type": "car"},
        headers=h_admin,
    ).json()
    s_res = client.post(
        f"/api/admin/areas/{a1['area_id']}/slots",
        json={"slot_number": "C-02", "vehicle_type": "car"},
        headers=h_admin,
    ).json()
    s_occ = client.post(
        f"/api/admin/areas/{a1['area_id']}/slots",
        json={"slot_number": "C-03", "vehicle_type": "car"},
        headers=h_admin,
    ).json()
    s_inact = client.post(
        f"/api/admin/areas/{a1['area_id']}/slots",
        json={"slot_number": "C-04", "vehicle_type": "car"},
        headers=h_admin,
    ).json()
    client.post(
        f"/api/admin/slots/{s_inact['slot_id']}/status",
        json={"is_active": False},
        headers=h_admin,
    )
    client.post(
        f"/api/admin/areas/{a2['area_id']}/slots",
        json={"slot_number": "M-01", "vehicle_type": "motorcycle"},
        headers=h_admin,
    )

    now = utcnow()
    v1 = Vehicle(
        owner_id=driver.user_id,
        plate_display="RES-1",
        plate_normalized="RES1",
        vehicle_type=VehicleType.CAR,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    v2 = Vehicle(
        owner_id=driver.user_id,
        plate_display="OCC-2",
        plate_normalized="OCC2",
        vehicle_type=VehicleType.CAR,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db_session.add_all([v1, v2])
    db_session.flush()

    from datetime import timedelta

    res_row = Reservation(
        reference="RES-TEST-1",
        user_id=driver.user_id,
        vehicle_id=v1.vehicle_id,
        slot_id=s_res["slot_id"],
        area_id=a1["area_id"],
        confirmed_at=now,
        expires_at=now + timedelta(minutes=15),
        status=ReservationStatus.CONFIRMED,
        area_name_snapshot="Central Parking",
        area_location_snapshot="Sector F-6",
        slot_number_snapshot="C-02",
        vehicle_plate_snapshot="RES1",
        vehicle_type_snapshot=VehicleType.CAR,
    )
    db_session.add(res_row)
    db_session.flush()
    db_session.add(
        LiveClaim(
            vehicle_id=v1.vehicle_id,
            slot_id=s_res["slot_id"],
            area_id=a1["area_id"],
            claim_type=ClaimType.RESERVATION,
            reservation_id=res_row.reservation_id,
            created_at=now,
        )
    )

    rate_row = db_session.query(ParkingRate).filter_by(area_id=a1["area_id"]).first()
    sess = ParkingSession(
        vehicle_id=v2.vehicle_id,
        slot_id=s_occ["slot_id"],
        area_id=a1["area_id"],
        rate_id=rate_row.rate_id,
        entry_operator_id=admin.user_id,
        entry_time=now,
        hourly_rate_snapshot=Decimal("100.00"),
        area_name_snapshot="Central Parking",
        area_location_snapshot="Sector F-6",
        slot_number_snapshot="C-03",
        vehicle_plate_snapshot="OCC2",
        vehicle_type_snapshot=VehicleType.CAR,
        status=SessionStatus.ACTIVE,
    )
    db_session.add(sess)
    db_session.flush()
    db_session.add(
        LiveClaim(
            vehicle_id=v2.vehicle_id,
            slot_id=s_occ["slot_id"],
            area_id=a1["area_id"],
            claim_type=ClaimType.SESSION,
            session_id=sess.session_id,
            created_at=now,
        )
    )
    db_session.commit()

    # TC-13: Four slot states accurately counted
    _login_csrf(client, "drv@test.local")
    central_grid = client.get(f"/api/areas/{a1['area_id']}/slots").json()
    assert central_grid["area"]["counts"]["available"] == 1
    assert central_grid["area"]["counts"]["reserved"] == 1
    assert central_grid["area"]["counts"]["occupied"] == 1
    assert central_grid["area"]["counts"]["inactive"] == 1
    assert {s["slot_number"]: s["status"] for s in central_grid["slots"]} == {
        "C-01": "available",
        "C-02": "reserved",
        "C-03": "occupied",
        "C-04": "inactive",
    }

    # TC-14: Search by area & motorcycle type
    moto_search = client.get("/api/areas?q=Bike&vehicle_type=motorcycle").json()
    assert len(moto_search) == 1
    assert moto_search[0]["name"] == "Bike Hub"
    assert Decimal(str(moto_search[0]["current_hourly_rate"])) == Decimal("50.00")


def test_tc33_tc34_attendant_provisioning_and_revocation(client: TestClient, db_session: Session):
    _seed_user(db_session, "admin@test.local", UserRole.ADMIN, "Admin")
    h_admin = _login_csrf(client, "admin@test.local")

    area_a = client.post(
        "/api/admin/areas",
        json={"name": "Area A", "location": "Loc A", "hourly_rate": "100.00"},
        headers=h_admin,
    ).json()
    area_b = client.post(
        "/api/admin/areas",
        json={"name": "Area B", "location": "Loc B", "hourly_rate": "120.00"},
        headers=h_admin,
    ).json()

    att = client.post(
        "/api/admin/attendants",
        json={
            "name": "Attendant A",
            "email": "atta@test.local",
            "password": "Password123!",
            "area_ids": [area_a["area_id"]],
        },
        headers=h_admin,
    )
    assert att.status_code == 201
    att_id = att.json()["user_id"]

    # TC-33: Attendant can access Area A only, blocked from Area B
    _login_csrf(client, "atta@test.local")
    areas = client.get("/api/areas").json()
    assert [a["area_id"] for a in areas] == [area_a["area_id"]]
    assert client.get(f"/api/areas/{area_a['area_id']}/slots").status_code == 200
    assert client.get(f"/api/areas/{area_b['area_id']}/slots").status_code == 403

    # TC-34: Admin removes Area A assignment -> access immediately revoked
    h_admin = _login_csrf(client, "admin@test.local")
    upd = client.put(
        f"/api/admin/attendants/{att_id}/areas",
        json={"area_ids": []},
        headers=h_admin,
    )
    assert upd.status_code == 200

    _login_csrf(client, "atta@test.local")
    assert client.get(f"/api/areas/{area_a['area_id']}/slots").status_code == 403

    # Deactivate attendant account -> login blocked and existing sessions revoked
    h_admin = _login_csrf(client, "admin@test.local")
    deact = client.post(
        f"/api/admin/users/{att_id}/status",
        json={"is_active": False},
        headers=h_admin,
    )
    assert deact.status_code == 200
    assert (
        client.post(
            "/api/auth/login", json={"email": "atta@test.local", "password": "Password123!"}
        ).status_code
        == 403
    )


def test_tc46_db_integrity_constraints(db_session: Session):
    now = utcnow()
    # Foreign key rejects missing area
    bad_slot = ParkingSlot(
        area_id=999999,
        slot_number="Z-01",
        vehicle_type=VehicleType.CAR,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db_session.add(bad_slot)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Unique normalized plate enforced at DB layer
    v1 = Vehicle(
        owner_id=None,
        plate_display="DB-1",
        plate_normalized="DB1",
        vehicle_type=VehicleType.CAR,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    v2 = Vehicle(
        owner_id=None,
        plate_display="DB 1",
        plate_normalized="DB1",
        vehicle_type=VehicleType.CAR,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db_session.add(v1)
    db_session.commit()
    db_session.add(v2)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
