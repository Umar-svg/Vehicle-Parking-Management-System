from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import set_clock_override, utcnow
from app.models.entities import User, UserRole
from app.security import hash_password


def _create_user(
    db: Session, *, name: str, email: str, password: str, role: UserRole, is_active: bool = True
) -> User:
    now = utcnow()
    u = User(
        name=name,
        email=email.lower(),
        phone="0300-0000000",
        password_hash=hash_password(password),
        role=role,
        is_active=is_active,
        created_at=now,
        updated_at=now,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


def _login(client: TestClient, email: str, password: str):
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    return res


def test_health_endpoint(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["display_timezone"] == "Asia/Karachi"


def test_tc01_driver_registration(client: TestClient, db_session: Session):
    # Valid driver self-registration
    res = client.post(
        "/api/auth/register",
        json={
            "name": "Sara Ali",
            "email": "Sara.Ali@example.com",
            "phone": "0300-1234567",
            "password": "Password123!",
        },
    )
    assert res.status_code == 201
    data = res.json()
    assert data["role"] == "driver"
    assert data["email"] == "sara.ali@example.com"

    # Duplicate email rejected (case-insensitive)
    dup = client.post(
        "/api/auth/register",
        json={
            "name": "Sara Duplicate",
            "email": "sara.ali@example.com",
            "password": "Password123!",
        },
    )
    assert dup.status_code == 409

    # Attempt to supply role=admin rejected (FR-01)
    esc = client.post(
        "/api/auth/register",
        json={
            "name": "Sneaky Admin",
            "email": "sneaky@example.com",
            "password": "Password123!",
            "role": "admin",
        },
    )
    assert esc.status_code == 422


def test_tc02_login_roles_and_invalid(client: TestClient, db_session: Session):
    _create_user(db_session, name="Admin", email="admin@test.local", password="Password123!", role=UserRole.ADMIN)
    _create_user(db_session, name="Att", email="att@test.local", password="Password123!", role=UserRole.ATTENDANT)
    _create_user(db_session, name="Drv", email="drv@test.local", password="Password123!", role=UserRole.DRIVER)
    _create_user(
        db_session,
        name="Inactive",
        email="off@test.local",
        password="Password123!",
        role=UserRole.DRIVER,
        is_active=False,
    )

    for email, expected_role in [
        ("admin@test.local", "admin"),
        ("att@test.local", "attendant"),
        ("drv@test.local", "driver"),
    ]:
        r = _login(client, email, "Password123!")
        assert r.status_code == 200
        assert r.json()["user"]["role"] == expected_role
        assert "csrf_token" in r.json()

    # Wrong password blocked
    bad = _login(client, "drv@test.local", "WrongPass999!")
    assert bad.status_code == 401

    # Inactive account blocked
    off = _login(client, "off@test.local", "Password123!")
    assert off.status_code == 403


def test_tc03_logout_ends_session(client: TestClient, db_session: Session):
    _create_user(db_session, name="Drv", email="drv@test.local", password="Password123!", role=UserRole.DRIVER)
    login_res = _login(client, "drv@test.local", "Password123!")
    csrf = login_res.json()["csrf_token"]

    assert client.get("/api/auth/me").status_code == 200

    # Logout without CSRF fails
    assert client.post("/api/auth/logout").status_code == 403

    # Logout with CSRF succeeds
    out = client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
    assert out.status_code == 200

    # Subsequent protected call requires login
    assert client.get("/api/auth/me").status_code == 401


def test_tc04_and_tc49_role_restrictions(client: TestClient, db_session: Session):
    _create_user(db_session, name="Att", email="att@test.local", password="Password123!", role=UserRole.ATTENDANT)
    login_res = _login(client, "att@test.local", "Password123!")
    csrf = login_res.json()["csrf_token"]

    # Attendant cannot edit driver profile (driver-only per FR-05)
    res = client.patch(
        "/api/profile",
        json={"name": "New Name", "phone": "0300-9999999"},
        headers={"X-CSRF-Token": csrf},
    )
    assert res.status_code == 403


def test_tc05_profile_and_password_change(client: TestClient, db_session: Session):
    _create_user(db_session, name="Drv", email="drv@test.local", password="OldPassword1!", role=UserRole.DRIVER)
    login_res = _login(client, "drv@test.local", "OldPassword1!")
    csrf = login_res.json()["csrf_token"]

    upd = client.patch(
        "/api/profile",
        json={"name": "Ayesha Updated", "phone": "0333-1112222"},
        headers={"X-CSRF-Token": csrf},
    )
    assert upd.status_code == 200
    assert upd.json()["name"] == "Ayesha Updated"
    assert upd.json()["phone"] == "0333-1112222"

    # Wrong current password rejected
    bad_pw = client.post(
        "/api/profile/change-password",
        json={"current_password": "WrongOldPassword!", "new_password": "NewPassword2!"},
        headers={"X-CSRF-Token": csrf},
    )
    assert bad_pw.status_code == 400

    # Valid password change succeeds
    ok_pw = client.post(
        "/api/profile/change-password",
        json={"current_password": "OldPassword1!", "new_password": "NewPassword2!"},
        headers={"X-CSRF-Token": csrf},
    )
    assert ok_pw.status_code == 200

    # Old password no longer works; new password works
    assert _login(client, "drv@test.local", "OldPassword1!").status_code == 401
    assert _login(client, "drv@test.local", "NewPassword2!").status_code == 200


def test_tc42_password_hash_and_idle_timeout_ignores_background_poll(
    client: TestClient, db_session: Session
):
    base = datetime(2026, 6, 1, 10, 0, 0)
    set_clock_override(base)
    _create_user(db_session, name="Drv", email="idle@test.local", password="Password123!", role=UserRole.DRIVER)

    # Stored hash is Argon2id, never plaintext
    stored = db_session.scalar(select(User).where(User.email == "idle@test.local"))
    assert stored is not None
    assert stored.password_hash.startswith("$argon2id$")
    assert "Password123!" not in stored.password_hash

    assert _login(client, "idle@test.local", "Password123!").status_code == 200

    # Background polling at +20 minutes does NOT refresh last_activity_at
    set_clock_override(base + timedelta(minutes=20))
    poll = client.get("/api/auth/me", headers={"X-Background-Poll": "1"})
    assert poll.status_code == 200

    # At +30 minutes from original activity (only 10 min after poll), session MUST expire!
    set_clock_override(base + timedelta(minutes=30))
    expired = client.get("/api/auth/me")
    assert expired.status_code == 401


def test_tc42_https_forwarded_proto_sets_secure_cookie(client: TestClient, db_session: Session):
    _create_user(db_session, name="HTTPS User", email="https@test.local", password="Password123!", role=UserRole.DRIVER)
    res = client.post(
        "/api/auth/login",
        json={"email": "https@test.local", "password": "Password123!"},
        headers={"X-Forwarded-Proto": "https, http"},
    )
    assert res.status_code == 200
    set_cookie = res.headers.get("set-cookie", "").lower()
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie
    assert "secure" in set_cookie

