from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.clock import to_utc_iso, utcnow
from app.config import settings
from app.models.entities import AttendantArea, ParkingArea, User, UserRole, UserSession
from app.schemas.auth import AssignedAreaBrief, UserOut
from app.security import (
    generate_csrf_token,
    generate_opaque_token,
    hash_password,
    hash_session_token,
    verify_password,
)


def serialize_user(db: Session, user: User) -> UserOut:
    assigned: list[AssignedAreaBrief] = []
    if user.role == UserRole.ATTENDANT:
        rows = db.execute(
            select(ParkingArea)
            .join(AttendantArea, AttendantArea.area_id == ParkingArea.area_id)
            .where(AttendantArea.user_id == user.user_id)
            .order_by(ParkingArea.name.asc())
        ).scalars().all()
        assigned = [
            AssignedAreaBrief(
                area_id=area.area_id,
                name=area.name,
                location=area.location,
                is_active=area.is_active,
            )
            for area in rows
        ]
    return UserOut(
        user_id=user.user_id,
        name=user.name,
        email=user.email,
        phone=user.phone,
        role=user.role,
        is_active=user.is_active,
        created_at=to_utc_iso(user.created_at) or "",
        assigned_areas=assigned,
    )


def register_driver(
    db: Session,
    *,
    name: str,
    email: str,
    phone: str | None,
    password: str,
) -> User:
    normalized_email = email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    now = utcnow()
    user = User(
        name=name.strip(),
        email=normalized_email,
        phone=phone.strip() if phone else None,
        password_hash=hash_password(password),
        role=UserRole.DRIVER,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )
    db.refresh(user)
    return user


def authenticate_user(db: Session, *, email: str, password: str) -> tuple[User, str, UserSession]:
    normalized_email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is inactive. Contact an administrator.",
        )

    now = utcnow()
    raw_token = generate_opaque_token()
    session_row = UserSession(
        session_token_hash=hash_session_token(raw_token),
        user_id=user.user_id,
        csrf_token=generate_csrf_token(),
        created_at=now,
        last_activity_at=now,
        expires_at=now + timedelta(hours=settings.session_absolute_hours),
        revoked_at=None,
    )
    db.add(session_row)
    db.commit()
    db.refresh(session_row)
    return user, raw_token, session_row


def revoke_session(db: Session, session_row: UserSession) -> None:
    session_row.revoked_at = utcnow()
    db.commit()


def revoke_all_user_sessions(
    db: Session, user_id: int, *, except_token_hash: str | None = None
) -> None:
    now = utcnow()
    stmt = select(UserSession).where(
        UserSession.user_id == user_id,
        UserSession.revoked_at.is_(None),
    )
    if except_token_hash is not None:
        stmt = stmt.where(UserSession.session_token_hash != except_token_hash)
    rows = db.scalars(stmt).all()
    for row in rows:
        row.revoked_at = now


def update_driver_profile(
    db: Session, user: User, *, name: str, phone: str | None
) -> User:
    if user.role != UserRole.DRIVER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only driver accounts can edit name and phone profile details.",
        )
    user.name = name.strip()
    user.phone = phone.strip() if phone else None
    user.updated_at = utcnow()
    db.commit()
    db.refresh(user)
    return user


def change_own_password(
    db: Session,
    user: User,
    current_session: UserSession,
    *,
    current_password: str,
    new_password: str,
) -> None:
    if not verify_password(current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    if current_password == new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from your current password.",
        )
    user.password_hash = hash_password(new_password)
    user.updated_at = utcnow()
    revoke_all_user_sessions(
        db, user.user_id, except_token_hash=current_session.session_token_hash
    )
    db.commit()
