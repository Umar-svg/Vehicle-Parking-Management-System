from dataclasses import dataclass
from datetime import timedelta
import re

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import utcnow
from app.config import settings
from app.database import get_db
from app.models.entities import AttendantArea, ParkingArea, User, UserRole, UserSession
from app.security import hash_session_token, verify_csrf_token

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
TAB_ID_PATTERN = re.compile(r"^t_[a-f0-9]{8,16}$")


def resolve_session_cookie_name(request: Request) -> str:
    """Return a tab-scoped HttpOnly cookie name when X-VPMS-Tab-Id is sent,
    allowing multiple roles to stay signed in independently across separate
    browser tabs while keeping every session HttpOnly, SameSite, and Secure."""
    raw_tab_id = request.headers.get("X-VPMS-Tab-Id", "").strip()
    if raw_tab_id and TAB_ID_PATTERN.fullmatch(raw_tab_id):
        return f"{settings.session_cookie_name}_{raw_tab_id}"
    return settings.session_cookie_name


@dataclass
class AuthContext:
    user: User
    session: UserSession


def get_auth_context(
    request: Request,
    db: Session = Depends(get_db),
) -> AuthContext:
    cookie_name = resolve_session_cookie_name(request)
    raw_token = request.cookies.get(cookie_name)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    token_hash = hash_session_token(raw_token)
    session_row = db.scalar(
        select(UserSession).where(UserSession.session_token_hash == token_hash)
    )
    if session_row is None or session_row.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is invalid or has ended. Please sign in again.",
        )

    now = utcnow()
    idle_limit = timedelta(minutes=settings.session_idle_timeout_minutes)
    if now >= session_row.expires_at or (now - session_row.last_activity_at) >= idle_limit:
        session_row.revoked_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired due to inactivity. Please sign in again.",
        )

    user = db.get(User, session_row.user_id)
    if user is None or not user.is_active:
        session_row.revoked_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive or unavailable.",
        )

    is_background_poll = (
        request.method == "GET" and request.headers.get("X-Background-Poll") == "1"
    )
    if request.method in UNSAFE_METHODS:
        provided_csrf = request.headers.get("X-CSRF-Token")
        if not verify_csrf_token(session_row.csrf_token, provided_csrf):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="CSRF validation failed. Please refresh and try again.",
            )

    if not is_background_poll:
        session_row.last_activity_at = now
        db.commit()

    return AuthContext(user=user, session=session_row)


def require_roles(*allowed_roles: UserRole):
    def _dep(ctx: AuthContext = Depends(get_auth_context)) -> AuthContext:
        if ctx.user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return ctx

    return _dep


def get_attendant_assigned_area_ids(
    db: Session, user_id: int, *, active_only: bool = False
) -> set[int]:
    stmt = select(AttendantArea.area_id).where(AttendantArea.user_id == user_id)
    if active_only:
        stmt = stmt.join(ParkingArea, ParkingArea.area_id == AttendantArea.area_id).where(
            ParkingArea.is_active.is_(True)
        )
    return set(db.scalars(stmt).all())


def assert_attendant_assigned_area(
    db: Session, user: User, area_id: int, *, require_active_area: bool = False
) -> None:
    if user.role != UserRole.ATTENDANT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Attendant role required.",
        )
    assigned = get_attendant_assigned_area_ids(
        db, user.user_id, active_only=require_active_area
    )
    if area_id not in assigned:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not assigned to this parking area.",
        )
