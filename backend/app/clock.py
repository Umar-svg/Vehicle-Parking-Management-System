from contextlib import contextmanager
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from app.config import settings

_clock_override: datetime | None = None


def utcnow() -> datetime:
    """Return current server UTC time as naive UTC datetime (matches MySQL DATETIME(6))."""
    if _clock_override is not None:
        return _clock_override
    return datetime.now(timezone.utc).replace(tzinfo=None)


def set_clock_override(dt: datetime | None) -> None:
    """Test-only helper to freeze/advance the server clock. Never exposed via API."""
    global _clock_override
    if dt is not None and dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    _clock_override = dt


@contextmanager
def override_clock(dt: datetime):
    previous = _clock_override
    set_clock_override(dt)
    try:
        yield
    finally:
        set_clock_override(previous)


def to_utc_iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt.isoformat(timespec="seconds") + "Z"


def get_display_tz() -> ZoneInfo:
    return ZoneInfo(settings.display_timezone)


def local_day_bounds_utc(date_str: str) -> tuple[datetime, datetime]:
    """Convert YYYY-MM-DD in display timezone (Asia/Karachi) to naive UTC [start, end) bounds."""
    tz = get_display_tz()
    y, m, d = (int(part) for part in date_str.split("-"))
    local_start = datetime(y, m, d, 0, 0, 0, tzinfo=tz)
    from datetime import timedelta

    local_end = local_start + timedelta(days=1)
    utc_start = local_start.astimezone(timezone.utc).replace(tzinfo=None)
    utc_end = local_end.astimezone(timezone.utc).replace(tzinfo=None)
    return utc_start, utc_end
