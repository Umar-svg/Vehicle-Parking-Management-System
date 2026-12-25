from datetime import datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.clock import set_clock_override, utcnow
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


def _setup(db: Session):
    now = utcnow()
    admin = User(name="Admin", email="admin@r.local", password_hash=hash_password("Password123!"), role=UserRole.ADMIN, is_active=True, created_at=now, updated_at=now)
    att1 = User(name="Att 1", email="att1@r.local", password_hash=hash_password("Password123!"), role=UserRole.ATTENDANT, is_active=True, created_at=now, updated_at=now)
    att2 = User(name="Att 2", email="att2@r.local", password_hash=hash_password("Password123!"), role=UserRole.ATTENDANT, is_active=True, created_at=now, updated_at=now)
    d1 = User(name="Driver 1", email="d1@r.local", password_hash=hash_password("Password123!"), role=UserRole.DRIVER, is_active=True, created_at=now, updated_at=now)
    d2 = User(name="Driver 2", email="d2@r.local", password_hash=hash_password("Password123!"), role=UserRole.DRIVER, is_active=True, created_at=now, updated_at=now)
    db.add_all([admin, att1, att2, d1, d2])
    db.flush()

    a1 = ParkingArea(name="Central", location="F-6", is_active=True, created_at=now, updated_at=now)
    a2 = ParkingArea(name="West", location="F-10", is_active=True, created_at=now, updated_at=now)
    db.add_all([a1, a2])
    db.flush()

    db.add_all(
        [
            ParkingRate(area_id=a1.area_id, hourly_rate=Decimal("100.00"), effective_at=now, created_by=admin.user_id),
            ParkingRate(area_id=a2.area_id, hourly_rate=Decimal("150.00"), effective_at=now, created_by=admin.user_id),
            AttendantArea(user_id=att1.user_id, area_id=a1.area_id, assigned_at=now),
            AttendantArea(user_id=att2.user_id, area_id=a1.area_id, assigned_at=now),
        ]
    )

    s1 = ParkingSlot(area_id=a1.area_id, slot_number="A-01", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
    s2 = ParkingSlot(area_id=a1.area_id, slot_number="A-02", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
    s3 = ParkingSlot(area_id=a2.area_id, slot_number="B-01", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
    db.add_all([s1, s2, s3])

    v1 = Vehicle(owner_id=d1.user_id, plate_display="CAR-1", plate_normalized="CAR1", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
    v2 = Vehicle(owner_id=d2.user_id, plate_display="CAR-2", plate_normalized="CAR2", vehicle_type=VehicleType.CAR, is_active=True, created_at=now, updated_at=now)
    db.add_all([v1, v2])
    db.commit()
    return {"admin": admin, "att1": att1, "att2": att2, "d1": d1, "d2": d2, "a1": a1, "a2": a2, "s1": s1, "s2": s2, "s3": s3, "v1": v1, "v2": v2}


def _login(client: TestClient, email: str) -> dict[str, str]:
    r = client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
    assert r.status_code == 200
    return {"X-CSRF-Token": r.json()["csrf_token"]}


def test_tc30_tc31_tc32_tc53_history_activity_and_notifications(client: TestClient, db_session: Session):
    base = datetime(2026, 9, 1, 5, 0, 0)  # 10:00 AM PKT
    set_clock_override(base)
    w = _setup(db_session)

    # 1) Driver 1 reserves and cancels -> confirmation + cancellation notifications
    h_d1 = _login(client, "d1@r.local")
    res_cancel = client.post(
        "/api/reservations",
        json={"vehicle_id": w["v1"].vehicle_id, "slot_id": w["s1"].slot_id},
        headers=h_d1,
    ).json()
    client.post(f"/api/reservations/{res_cancel['reservation_id']}/cancel", headers=h_d1)

    # 2) Driver 1 reserves and lets it expire -> expiry notification
    client.post(
        "/api/reservations",
        json={"vehicle_id": w["v1"].vehicle_id, "slot_id": w["s1"].slot_id},
        headers=h_d1,
    )
    set_clock_override(base + timedelta(minutes=16))

    # 3) Driver 1 reserves, enters via Att 1, checks out & pays -> completion notification
    client.post(
        "/api/reservations",
        json={"vehicle_id": w["v1"].vehicle_id, "slot_id": w["s1"].slot_id},
        headers=h_d1,
    )
    h_att1 = _login(client, "att1@r.local")
    t1 = client.post(
        "/api/attendant/entries",
        json={"area_id": w["a1"].area_id, "vehicle_id": w["v1"].vehicle_id},
        headers=h_att1,
    ).json()

    # Att 2 checks in Driver 2
    h_att2 = _login(client, "att2@r.local")
    t2 = client.post(
        "/api/attendant/entries",
        json={"area_id": w["a1"].area_id, "vehicle_id": w["v2"].vehicle_id, "slot_id": w["s2"].slot_id},
        headers=h_att2,
    ).json()

    set_clock_override(base + timedelta(minutes=76))
    h_att1 = _login(client, "att1@r.local")
    client.post(f"/api/sessions/{t1['session_id']}/checkout", headers=h_att1)
    client.post(
        f"/api/sessions/{t1['session_id']}/payments",
        json={"method": "cash", "amount": "100.00"},
        headers=h_att1,
    )

    # TC-30: Attendant 1 activity shows ONLY own session t1, not Attendant 2's session t2
    act1 = client.get("/api/attendant/activity").json()
    assert [s["session_id"] for s in act1] == [t1["session_id"]]

    # TC-30 & TC-31: Driver 1 history shows ONLY own session t1; all 4 notification types exist
    h_d1 = _login(client, "d1@r.local")
    hist1 = client.get("/api/driver/history").json()
    assert [s["session_id"] for s in hist1] == [t1["session_id"]]

    notifs = client.get("/api/notifications").json()
    event_types = {n["event_type"] for n in notifs["items"]}
    assert event_types == {
        "reservation_confirmed",
        "reservation_cancelled",
        "reservation_expired",
        "parking_completed",
    }
    first_notice_id = notifs["items"][0]["notice_id"]

    # TC-32: Driver 1 marks own notice read; Driver 2 CANNOT mark Driver 1's notice
    marked = client.post(f"/api/notifications/{first_notice_id}/read", headers=h_d1)
    assert marked.status_code == 200
    assert marked.json()["is_read"] is True

    h_d2 = _login(client, "d2@r.local")
    assert client.post(f"/api/notifications/{first_notice_id}/read", headers=h_d2).status_code == 403


def test_tc35_tc36_tc37_tc38_tc39_tc54_admin_controls_reports_and_history_preservation(
    client: TestClient, db_session: Session
):
    # 2026-09-10 20:00 UTC = 2026-09-11 01:00 AM Asia/Karachi! (Tests local date filtering!)
    base = datetime(2026, 9, 10, 20, 0, 0)
    set_clock_override(base)
    w = _setup(db_session)

    # TC-36: Hold minutes 20 accepted, 4 rejected
    h_admin = _login(client, "admin@r.local")
    assert (
        client.patch(
            "/api/admin/settings/hold-minutes",
            json={"reservation_hold_minutes": 4},
            headers=h_admin,
        ).status_code
        == 422
    )
    assert (
        client.patch(
            "/api/admin/settings/hold-minutes",
            json={"reservation_hold_minutes": 20},
            headers=h_admin,
        ).json()["reservation_hold_minutes"]
        == 20
    )

    # New reservation gets 20 minutes hold (1200s)
    h_d1 = _login(client, "d1@r.local")
    res = client.post(
        "/api/reservations",
        json={"vehicle_id": w["v1"].vehicle_id, "slot_id": w["s1"].slot_id},
        headers=h_d1,
    ).json()
    assert res["remaining_seconds"] == 1200

    # Att 1 checks in Driver 1 -> Driver 1 has active parking -> admin CANNOT deactivate Driver 1 (TC-35)
    h_att1 = _login(client, "att1@r.local")
    t1 = client.post(
        "/api/attendant/entries",
        json={"area_id": w["a1"].area_id, "vehicle_id": w["v1"].vehicle_id},
        headers=h_att1,
    ).json()

    h_admin = _login(client, "admin@r.local")
    assert (
        client.post(
            f"/api/admin/users/{w['d1'].user_id}/status",
            json={"is_active": False},
            headers=h_admin,
        ).status_code
        == 409
    )

    # Complete session after 90 min -> PKR 200 paid on 2026-09-11 Asia/Karachi
    set_clock_override(base + timedelta(minutes=90))
    h_att1 = _login(client, "att1@r.local")
    client.post(f"/api/sessions/{t1['session_id']}/checkout", headers=h_att1)
    client.post(
        f"/api/sessions/{t1['session_id']}/payments",
        json={"method": "simulated_digital", "amount": "200.00", "local_reference": "REP-900"},
        headers=h_att1,
    )

    # TC-37: Dashboard revenue on 2026-09-11 (PKT) == PKR 200, on 2026-09-10 (PKT) == PKR 0
    h_admin = _login(client, "admin@r.local")
    dash_11 = client.get("/api/admin/dashboard?date=2026-09-11").json()
    assert Decimal(str(dash_11["paid_revenue_for_date"])) == Decimal("200.00")
    assert dash_11["paid_transactions_for_date"] == 1
    dash_10 = client.get("/api/admin/dashboard?date=2026-09-10").json()
    assert Decimal(str(dash_10["paid_revenue_for_date"])) == Decimal("0.00")

    # TC-38: Search/filter records
    sess_recs = client.get(
        f"/api/admin/records?record_type=sessions&area_id={w['a1'].area_id}&status=completed&date_from=2026-09-11&date_to=2026-09-11"
    ).json()
    assert len(sess_recs) == 1
    pay_recs = client.get("/api/admin/records?record_type=payments&q=REP-900").json()
    assert len(pay_recs) == 1

    # TC-39: Report counts, totals, live occupancy separation, and CSV export
    rep = client.get(
        f"/api/admin/reports?date_from=2026-09-11&date_to=2026-09-11&area_id={w['a1'].area_id}"
    ).json()
    assert rep["entries_count"] == 1
    assert rep["completions_count"] == 1
    assert Decimal(str(rep["paid_revenue_total"])) == Decimal("200.00")
    assert Decimal(str(rep["simulated_digital_revenue"])) == Decimal("200.00")
    assert rep["current_live_occupancy"]["occupied"] == 0
    assert rep["current_live_occupancy"]["available"] == 2

    csv_res = client.get(
        f"/api/admin/reports/export.csv?date_from=2026-09-11&date_to=2026-09-11&area_id={w['a1'].area_id}"
    )
    assert csv_res.status_code == 200
    assert "Central" in csv_res.text and "200.00" in csv_res.text

    # TC-35 & TC-54 (IR-06): Deactivate eligible driver, deactivate area, change rate & area name ->
    # completed history, ticket, fee, and receipt remain 100% preserved!
    assert (
        client.post(
            f"/api/admin/users/{w['d1'].user_id}/status",
            json={"is_active": False},
            headers=h_admin,
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/admin/areas/{w['a1'].area_id}/rate",
            json={"hourly_rate": "500.00"},
            headers=h_admin,
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/admin/areas/{w['a1'].area_id}",
            json={"name": "Central Renamed", "location": "New Loc"},
            headers=h_admin,
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/admin/areas/{w['a1'].area_id}/status",
            json={"is_active": False},
            headers=h_admin,
        ).status_code
        == 200
    )

    receipt_after = client.get(f"/api/sessions/{t1['session_id']}/receipt").json()
    assert receipt_after["area_name"] == "Central"
    assert Decimal(str(receipt_after["hourly_rate_snapshot"])) == Decimal("100.00")
    assert Decimal(str(receipt_after["amount_paid"])) == Decimal("200.00")
