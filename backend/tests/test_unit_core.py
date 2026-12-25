from decimal import Decimal

import pytest

from app.security import (
    calculate_parking_fee,
    generate_csrf_token,
    generate_opaque_token,
    hash_password,
    hash_session_token,
    normalize_plate,
    verify_csrf_token,
    verify_password,
)


def test_argon2id_hashing_and_salting():
    h1 = hash_password("StrongPass123!")
    h2 = hash_password("StrongPass123!")
    assert h1.startswith("$argon2id$")
    assert h1 != h2
    assert verify_password("StrongPass123!", h1) is True
    assert verify_password("WrongPass123!", h1) is False


def test_plate_normalization():
    assert normalize_plate("ABC-123") == "ABC123"
    assert normalize_plate("  abc 123 ") == "ABC123"
    assert normalize_plate("ABC_123") == "ABC123"
    assert normalize_plate("MTR-404") == "MTR404"


@pytest.mark.parametrize(
    ("seconds", "rate", "expected_hours", "expected_fee"),
    [
        (0, Decimal("100.00"), 0, Decimal("0.00")),
        (1, Decimal("100.00"), 1, Decimal("100.00")),
        (3599, Decimal("100.00"), 1, Decimal("100.00")),
        (3600, Decimal("100.00"), 1, Decimal("100.00")),
        (3601, Decimal("100.00"), 2, Decimal("200.00")),
        (5400, Decimal("100.00"), 2, Decimal("200.00")),
        (5400, Decimal("0.00"), 2, Decimal("0.00")),
    ],
)
def test_fee_calculation_boundaries(seconds, rate, expected_hours, expected_fee):
    hours, fee = calculate_parking_fee(seconds, rate)
    assert hours == expected_hours
    assert fee == expected_fee


def test_opaque_and_csrf_tokens():
    t1 = generate_opaque_token()
    t2 = generate_opaque_token()
    assert t1 != t2
    assert len(hash_session_token(t1)) == 64

    csrf = generate_csrf_token()
    assert verify_csrf_token(csrf, csrf) is True
    assert verify_csrf_token(csrf, "bad-token") is False
    assert verify_csrf_token(csrf, None) is False
