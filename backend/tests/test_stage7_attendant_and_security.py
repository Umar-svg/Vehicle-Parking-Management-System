"""Dedicated tests for Attendant Dashboard/Profile and complete TC-49 / IR-01 / NFR-03 authorization matrix."""
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.clock import utcnow
from app.models.entities import (
    AttendantArea,
    ParkingArea,
    ParkingRate,
    ParkingSlot,
    User,
    UserRole,
    Vehicle,
    VehicleType,
)
from app.security import hash_password


def _seed_authz_world(db: Session):
    now = utcnow()
    admin = User(
        name="Admin User",
        email="admin@authz.local",
        password_hash=hash_password("Password123!"),
        role=UserRole.ADMIN,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    att_a = User(
        name="Bilal Attendant",
        email="atta@authz.local",
        phone="0301-1111111",
        password_hash=hash_password("Password123!"),
        role=UserRole.ATTENDANT,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    att_b = User(
        name="Kamran Attendant",
        email="attb@authz.local",
        phone="0301-2222222",
        password_hash=hash_password("Password123!"),
        role=UserRole.ATTENDANT,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    d1 = User(
        name="Driver One",
        email="d1@authz.local",
        password_hash=hash_password("Password123!"),
        role=UserRole.DRIVER,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    d2 = User(
        name="Driver Two",
        email="d2@authz.local",
        password_hash=hash_password("Password123!"),
        role=UserRole.DRIVER,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add_all([admin, att_a, att_b, d1, d2])
    db.flush()

    area_a = ParkingArea(name="Area A", location="Sector F-6", is_active=True, created_at=now, updated_at=now)
    area_b = ParkingArea(name="Area B", location="Sector F-10", is_active=True, created_at=now, updated_at=now)
    db.add_all([area_a, area_b])
    db.flush()

    db.add_all(
        [
            ParkingRate(area_id=area_a.area_id, hourly_rate=Decimal("100.00"), effective_at=now, created_by=admin.user_id),
            ParkingRate(area_id=area_b.area_id, hourly_rate=Decimal("120.00"), effective_at=now, created_by=admin.user_id),
            AttendantArea(user_id=att_a.user_id, area_id=area_a.area_id, assigned_at=now),
            AttendantArea(user_id=att_b.user_id, area_id=area_b.area_id, assigned_at=now),
        ]
    )

    slot_a = ParkingSlot(area_id=area_a.area_id, slot_number="A-01", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
    slot_b = ParkingSlot(area_id=area_b.area_id, slot_number="B-01", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
    db.add_all([slot_a, slot_b])

    v1 = Vehicle(owner_id=d1.user_id, plate_display="AAA-111", plate_normalized="AAA111", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
    v2 = Vehicle(owner_id=d2.user_id, plate_display="BBB-222", plate_normalized="BBB222", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
    db.add_all([v1, v2])
    db.commit()

    return {
        "admin": admin,
        "att_a": att_a,
        "att_b": att_b,
        "d1": d1,
        "d2": d2,
        "area_a": area_a,
        "area_b": area_b,
        "slot_a": slot_a,
        "slot_b": slot_b,
        "v1": v1,
        "v2": v2,
    }


def _login(client: TestClient, email: str) -> dict[str, str]:
    res = client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
    assert res.status_code == 200, res.text
    return {"X-CSRF-Token": res.json()["csrf_token"]}


def test_tc49_driver_blocked_from_admin_endpoints_and_foreign_ticket(
    client: TestClient, db_session: Session
):
    """Explicitly closes TC-49 (IR-01): Driver denied admin APIs & foreign driver ticket."""
    w = _seed_authz_world(db_session)

    # Unauthenticated calls must return 401
    assert client.get("/api/admin/dashboard").status_code == 401
    assert client.get("/api/attendant/dashboard").status_code == 401
    assert client.get("/api/vehicles").status_code == 401

    # Attendant A checks in Driver 1 so Driver 1 has a ticket
    h_att_a = _login(client, "atta@authz.local")
    t1 = client.post(
        "/api/attendant/entries",
        json={"area_id": w["area_a"].area_id, "vehicle_id": w["v1"].vehicle_id, "slot_id": w["slot_a"].slot_id},
        headers=h_att_a,
    ).json()

    # Driver 2 attempts direct access to Admin dashboard/APIs, Attendant APIs, and Driver 1's ticket
    h_d2 = _login(client, "d2@authz.local")
    assert client.get("/api/admin/dashboard").status_code == 403
    assert client.get("/api/admin/users").status_code == 403
    assert client.get("/api/admin/reports").status_code == 403
    assert client.get("/api/admin/records?record_type=sessions").status_code == 403
    assert (
        client.post(
            "/api/admin/areas",
            json={"name": "Rogue Lot", "location": "X", "hourly_rate": "50.00"},
            headers=h_d2,
        ).status_code
        == 403
    )
    assert (
        client.patch(
            "/api/admin/settings/hold-minutes",
            json={"reservation_hold_minutes": 25},
            headers=h_d2,
        ).status_code
        == 403
    )
    assert client.get("/api/attendant/dashboard").status_code == 403
    assert client.get(f"/api/tickets/{t1['reference']}").status_code == 403
    assert client.get(f"/api/sessions/{t1['session_id']}").status_code == 403


def test_attendant_blocked_from_admin_and_unassigned_areas(
    client: TestClient, db_session: Session
):
    """Phase 5I & NFR-03: Attendant cannot access admin APIs or unassigned parking areas."""
    w = _seed_authz_world(db_session)

    # Attendant B creates a session in Area B
    h_att_b = _login(client, "attb@authz.local")
    sess_b = client.post(
        "/api/attendant/entries",
        json={"area_id": w["area_b"].area_id, "vehicle_id": w["v2"].vehicle_id, "slot_id": w["slot_b"].slot_id},
        headers=h_att_b,
    ).json()

    # Attendant A (assigned strictly to Area A) attempts Admin & Area B actions -> all 403
    h_att_a = _login(client, "atta@authz.local")
    assert client.get("/api/admin/dashboard").status_code == 403
    assert client.get("/api/admin/users").status_code == 403
    assert (
        client.post(
            "/api/admin/areas",
            json={"name": "Unauthorized Lot", "location": "Y", "hourly_rate": "100.00"},
            headers=h_att_a,
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/admin/areas/{w['area_a'].area_id}/rate",
            json={"hourly_rate": "500.00"},
            headers=h_att_a,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/admin/attendants",
            json={
                "name": "Other",
                "email": "other@authz.local",
                "password": "Password123!",
                "area_ids": [w["area_a"].area_id],
            },
            headers=h_att_a,
        ).status_code
        == 403
    )

    # Unassigned Area B operations all denied
    assert (
        client.get(f"/api/attendant/vehicles/lookup?plate=BBB222&area_id={w['area_b'].area_id}").status_code
        == 403
    )
    assert (
        client.post(
            "/api/attendant/entries",
            json={"area_id": w["area_b"].area_id, "vehicle_id": w["v1"].vehicle_id, "slot_id": w["slot_b"].slot_id},
            headers=h_att_a,
        ).status_code
        == 403
    )
    assert client.get(f"/api/attendant/sessions?area_id={w['area_b'].area_id}").status_code == 403
    assert client.post(f"/api/sessions/{sess_b['session_id']}/checkout", headers=h_att_a).status_code == 403
    assert client.get(f"/api/sessions/{sess_b['session_id']}").status_code == 403
    assert client.get(f"/api/tickets/{sess_b['reference']}").status_code == 403


def test_attendant_dashboard_and_profile_security(client: TestClient, db_session: Session):
    """Phase 5A/5B: Dedicated Attendant Dashboard & Profile expose only authorized non-sensitive info."""
    w = _seed_authz_world(db_session)

    # Attendant B creates a session in Area B (must NOT appear on Attendant A's dashboard)
    h_att_b = _login(client, "attb@authz.local")
    client.post(
        "/api/attendant/entries",
        json={"area_id": w["area_b"].area_id, "vehicle_id": w["v2"].vehicle_id, "slot_id": w["slot_b"].slot_id},
        headers=h_att_b,
    )

    # Attendant A checks in Driver 1 in Area A and freezes checkout
    h_att_a = _login(client, "atta@authz.local")
    t_a = client.post(
        "/api/attendant/entries",
        json={"area_id": w["area_a"].area_id, "vehicle_id": w["v1"].vehicle_id, "slot_id": w["slot_a"].slot_id},
        headers=h_att_a,
    ).json()
    client.post(f"/api/sessions/{t_a['session_id']}/checkout", headers=h_att_a)

    # Call /api/attendant/dashboard
    dash_res = client.get("/api/attendant/dashboard")
    assert dash_res.status_code == 200
    dash = dash_res.json()

    assert dash["attendant"]["name"] == "Bilal Attendant"
    assert dash["attendant"]["email"] == "atta@authz.local"
    assert dash["attendant"]["role"] == "attendant"
    assert dash["attendant"]["is_active"] is True
    assert "password_hash" not in dash["attendant"]
    assert [a["area_id"] for a in dash["assigned_areas"]] == [w["area_a"].area_id]
    assert dash["summary"]["assigned_area_count"] == 1
    assert dash["summary"]["awaiting_payment_count"] == 1
    assert [s["session_id"] for s in dash["awaiting_payment_sessions"]] == [t_a["session_id"]]
    assert [s["session_id"] for s in dash["recent_activity"]] == [t_a["session_id"]]

    # Attendant can change own password via /api/profile/change-password, but cannot PATCH /api/profile
    assert (
        client.patch(
            "/api/profile",
            json={"name": "Self Edited", "phone": "0300-0000000"},
            headers=h_att_a,
        ).status_code
        == 403
    )
    pw_res = client.post(
        "/api/profile/change-password",
        json={"current_password": "Password123!", "new_password": "NewAttPassword9!"},
        headers=h_att_a,
    )
    assert pw_res.status_code == 200


def test_three_simultaneous_tab_sessions_isolated_and_shared_db(
    client: TestClient, db_session: Session
):
    """Per-tab HttpOnly cookies allow Admin, Driver, and Attendant to stay signed in
    simultaneously on one shared browser cookie jar while sharing live DB state."""
    w = _seed_authz_world(db_session)

    t_admin = {"X-VPMS-Tab-Id": "t_111111111111"}
    t_driver = {"X-VPMS-Tab-Id": "t_222222222222"}
    t_att = {"X-VPMS-Tab-Id": "t_333333333333"}

    # Log in all three roles on ONE TestClient (shared cookie jar) using distinct tab IDs
    r_adm = client.post(
        "/api/auth/login",
        json={"email": "admin@authz.local", "password": "Password123!"},
        headers=t_admin,
    )
    r_drv = client.post(
        "/api/auth/login",
        json={"email": "d1@authz.local", "password": "Password123!"},
        headers=t_driver,
    )
    r_att = client.post(
        "/api/auth/login",
        json={"email": "atta@authz.local", "password": "Password123!"},
        headers=t_att,
    )
    assert r_adm.status_code == 200
    assert r_drv.status_code == 200
    assert r_att.status_code == 200

    # Verify three separate HttpOnly cookies were issued
    assert "vpms_session_t_111111111111" in client.cookies
    assert "vpms_session_t_222222222222" in client.cookies
    assert "vpms_session_t_333333333333" in client.cookies

    h_admin = {**t_admin, "X-CSRF-Token": r_adm.json()["csrf_token"]}
    h_driver = {**t_driver, "X-CSRF-Token": r_drv.json()["csrf_token"]}
    h_att = {**t_att, "X-CSRF-Token": r_att.json()["csrf_token"]}

    # All three /api/auth/me calls return their own independent identities simultaneously
    assert client.get("/api/auth/me", headers=t_admin).json()["user"]["role"] == "admin"
    assert client.get("/api/auth/me", headers=t_driver).json()["user"]["role"] == "driver"
    assert client.get("/api/auth/me", headers=t_att).json()["user"]["role"] == "attendant"

    # Cross-role endpoints are still strictly enforced per tab
    assert client.get("/api/admin/dashboard", headers=t_driver).status_code == 403
    assert client.get("/api/admin/dashboard", headers=t_att).status_code == 403
    assert client.get("/api/attendant/dashboard", headers=t_admin).status_code == 403

    # Driver reserves slot_a in Tab 2 -> Admin (Tab 1) & Attendant (Tab 3) immediately see reserved=1
    res_book = client.post(
        "/api/reservations",
        json={"vehicle_id": w["v1"].vehicle_id, "slot_id": w["slot_a"].slot_id},
        headers=h_driver,
    )
    assert res_book.status_code == 201

    adm_dash = client.get("/api/admin/dashboard", headers=t_admin).json()
    att_dash = client.get("/api/attendant/dashboard", headers=t_att).json()
    assert adm_dash["slot_totals"]["reserved"] == 1
    assert att_dash["summary"]["reserved_slots_total"] == 1

    # Logging out Driver (Tab 2) revokes ONLY Tab 2; Admin (Tab 1) & Attendant (Tab 3) remain active
    assert client.post("/api/auth/logout", headers=h_driver).status_code == 200
    assert client.get("/api/auth/me", headers=t_driver).status_code == 401
    assert client.get("/api/auth/me", headers=t_admin).status_code == 200
    assert client.get("/api/auth/me", headers=t_att).status_code == 200

    # Attendant checks in the reserved vehicle in Tab 3 -> Admin Dashboard immediately shows occupied=1
    tkt = client.post(
        "/api/attendant/entries",
        json={"area_id": w["area_a"].area_id, "vehicle_id": w["v1"].vehicle_id},
        headers=h_att,
    )
    assert tkt.status_code == 201
    adm_dash2 = client.get("/api/admin/dashboard", headers=t_admin).json()
    assert adm_dash2["slot_totals"]["occupied"] == 1
    assert adm_dash2["live_sessions_count"] == 1

    # Admin updates hold minutes in Tab 1 -> Attendant (Tab 3) stays authenticated
    assert (
        client.patch(
            "/api/admin/settings/hold-minutes",
            json={"reservation_hold_minutes": 20},
            headers=h_admin,
        ).status_code
        == 200
    )
    assert client.get("/api/auth/me", headers=t_att).status_code == 200

    # Invalid/malicious X-VPMS-Tab-Id falls back safely (never crashes or leaks cookies)
    assert client.get("/api/auth/me", headers={"X-VPMS-Tab-Id": "../evil;path=/"}).status_code == 401
