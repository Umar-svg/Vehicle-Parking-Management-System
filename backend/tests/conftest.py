import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from app.clock import set_clock_override
from app.config import settings
from app.database import build_engine, get_db
from app.main import app
from app.models import Base

TABLES_TRUNCATE_ORDER = [
    "notifications",
    "live_claims",
    "payments",
    "parking_tickets",
    "parking_sessions",
    "reservations",
    "attendant_areas",
    "parking_slots",
    "parking_rates",
    "parking_areas",
    "vehicles",
    "user_sessions",
    "settings",
    "users",
]


def _assert_safe_test_db() -> None:
    if not settings.test_db_password or settings.test_db_password.startswith("CHANGE_ME"):
        pytest.skip("TEST_DB_PASSWORD not configured in .env; skipping MySQL integration tests.")
    if settings.test_db_name == settings.db_name:
        raise RuntimeError(
            "SAFETY ABORT: TEST_DB_NAME must never equal DB_NAME. Refusing to run tests against development DB."
        )
    if "test" not in settings.test_db_name.lower():
        raise RuntimeError(
            f"SAFETY ABORT: TEST_DB_NAME ('{settings.test_db_name}') must contain 'test'."
        )


@pytest.fixture(scope="session")
def test_engine():
    _assert_safe_test_db()
    eng = build_engine(settings.test_database_url)
    Base.metadata.create_all(bind=eng)
    yield eng
    eng.dispose()


@pytest.fixture(scope="session")
def TestSessionLocal(test_engine):
    return sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)


@pytest.fixture(autouse=True)
def reset_clock():
    set_clock_override(None)
    yield
    set_clock_override(None)


@pytest.fixture
def db_session(TestSessionLocal) -> Generator[Session, None, None]:
    with TestSessionLocal() as db:
        db.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        for tbl in TABLES_TRUNCATE_ORDER:
            db.execute(text(f"TRUNCATE TABLE `{tbl}`"))
        db.execute(text("SET FOREIGN_KEY_CHECKS = 1"))
        db.commit()

    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def client(TestSessionLocal, db_session) -> Generator[TestClient, None, None]:
    def _override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()
