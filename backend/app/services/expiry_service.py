from datetime import datetime
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.clock import utcnow
from app.models.entities import (
    ClaimType,
    LiveClaim,
    Notification,
    NotificationType,
    Reservation,
    ReservationStatus,
)


def create_notification_dedup(
    db: Session,
    *,
    user_id: int,
    event_key: str,
    event_type: NotificationType,
    message: str,
    created_at: datetime | None = None,
) -> Notification | None:
    """Insert an in-app notification deduplicated by unique event_key."""
    existing = db.scalar(select(Notification).where(Notification.event_key == event_key))
    if existing is not None:
        return existing
    notice = Notification(
        user_id=user_id,
        event_key=event_key,
        event_type=event_type,
        message=message,
        is_read=False,
        created_at=created_at or utcnow(),
        read_at=None,
    )
    try:
        with db.begin_nested():
            db.add(notice)
            db.flush()
        return notice
    except IntegrityError:
        return db.scalar(select(Notification).where(Notification.event_key == event_key))


def expire_due_reservations(
    db: Session,
    *,
    now: datetime | None = None,
    commit: bool = True,
) -> int:
    """Atomically expire all confirmed reservations with expires_at <= now.

    Releases their live_claims and emits deduplicated in-app expiry notifications.
    Must be invoked before availability, reservation creation, vehicle entry, or deactivation checks.
    """
    current = now or utcnow()
    due_rows = db.scalars(
        select(Reservation)
        .where(
            Reservation.status == ReservationStatus.CONFIRMED,
            Reservation.expires_at <= current,
        )
        .order_by(Reservation.reservation_id.asc())
        .with_for_update()
    ).all()

    if not due_rows:
        return 0

    expired_count = 0
    for res in due_rows:
        if res.status != ReservationStatus.CONFIRMED or res.expires_at > current:
            continue
        res.status = ReservationStatus.EXPIRED
        res.closed_at = current

        claim = db.scalar(
            select(LiveClaim)
            .where(
                LiveClaim.claim_type == ClaimType.RESERVATION,
                LiveClaim.reservation_id == res.reservation_id,
            )
            .with_for_update()
        )
        if claim is not None:
            db.delete(claim)

        create_notification_dedup(
            db,
            user_id=res.user_id,
            event_key=f"reservation_expired:{res.reservation_id}",
            event_type=NotificationType.RESERVATION_EXPIRED,
            message=(
                f"Reservation {res.reference} for {res.vehicle_plate_snapshot} "
                f"at {res.area_name_snapshot} (Slot {res.slot_number_snapshot}) expired."
            ),
            created_at=current,
        )
        expired_count += 1

    if commit:
        db.commit()
    else:
        db.flush()
    return expired_count
