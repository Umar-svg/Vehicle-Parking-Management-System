import hashlib
import hmac
import math
import re
import secrets
from decimal import Decimal

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

_PLATE_NON_ALNUM = re.compile(r"[^A-Za-z0-9]+")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def generate_opaque_token() -> str:
    return secrets.token_urlsafe(32)


def hash_session_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_csrf_token() -> str:
    return secrets.token_hex(32)


def verify_csrf_token(expected: str, provided: str | None) -> bool:
    if not provided or not expected:
        return False
    return hmac.compare_digest(expected, provided)


def normalize_plate(raw_plate: str) -> str:
    """Normalize vehicle registration plate: strip non-alphanumeric chars and uppercase.

    Example: 'ABC-123', 'abc 123', 'ABC123' -> 'ABC123'.
    """
    cleaned = _PLATE_NON_ALNUM.sub("", raw_plate.strip()).upper()
    return cleaned


def calculate_parking_fee(elapsed_seconds: int, hourly_rate: Decimal) -> tuple[int, Decimal]:
    """Calculate billed started hours and PKR fee.

    Rule (DR-05 / FR-26):
    - Negative elapsed time is clamped to 0.
    - 0 seconds -> 0 billed hours -> PKR 0.00.
    - Otherwise ceiling(elapsed_seconds / 3600) * hourly_rate.
    """
    if elapsed_seconds <= 0:
        return 0, Decimal("0.00")
    billed_hours = math.ceil(elapsed_seconds / 3600)
    fee = (hourly_rate * Decimal(billed_hours)).quantize(Decimal("0.01"))
    return billed_hours, fee
