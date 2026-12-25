from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.clock import to_utc_iso, utcnow
from app.config import settings
from app.models.entities import (
    ClaimType,
    LiveClaim,
    NotificationType,
    ParkingArea,
    ParkingSlot,
    Reservation,
    ReservationStatus,
    Setting,
    User,
    UserRole,
    Vehicle,
)
from app.schemas.operations import ReservationOut
from app.services.expiry_service import create_notification_dedup, expire_due_reservations


def get_hold_minutes(db: Session) -> int:
    row = db.get(Setting, "reservation_hold_minutes")
    if row is None:
        return settings.default_hold_minutes
    try:
        val = int(row.setting_value)
        if 5 <= val <= 60:
            return val
    except ValueError:
        pass
    return settings.default_hold_minutes


def serialize_reservation(res: Reservation, now: datetime | None = None) -> ReservationOut:
    current = now or utcnow()
    remaining = 0
    if res.status == ReservationStatus.CONFIRMED and res.expires_at > current:
        remaining = int((res.expires_at - current).total_seconds())
    return ReservationOut(
        reservation_id=res.reservation_id,
        reference=res.reference,
        user_id=res.user_id,
        vehicle_id=res.vehicle_id,
        slot_id=res.slot_id,
        area_id=res.area_id,
        area_name=res.area_name_snapshot,
        area_location=res.area_location_snapshot,
        slot_number=res.slot_number_snapshot,
        vehicle_plate=res.vehicle_plate_snapshot,
        vehicle_type=res.vehicle_type_snapshot,
        confirmed_at=to_utc_iso(res.confirmed_at) or "",
        expires_at=to_utc_iso(res.expires_at) or "",
        closed_at=to_utc_iso(res.closed_at),
        status=res.status,
        remaining_seconds=remaining,
        server_time_utc=to_utc_iso(current) or "",
    )


def create_reservation(
    db: Session, driver: User, *, vehicle_id: int, slot_id: int
) -> ReservationOut:
    slot_lookup = db.get(ParkingSlot, slot_id)
    if slot_lookup is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parking slot not found.")

    # Consistent lock ordering: parking_areas -> parking_slots -> vehicles
    area = db.scalar(
        select(ParkingArea)
        .where(ParkingArea.area_id == slot_lookup.area_id)
        .with_for_update()
    )
    now = utcnow()
    expire_due_reservations(db, now=now, commit=False)

    slot = db.scalar(
        select(ParkingSlot).where(ParkingSlot.slot_id == slot_id).with_for_update()
    )
    vehicle = db.scalar(
        select(Vehicle).where(Vehicle.vehicle_id == vehicle_id).with_for_update()
    )

    if area is None or not area.is_active:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This parking area is inactive and cannot accept reservations.",
        )
    if slot is None or not slot.is_active:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This parking slot is inactive and cannot be reserved.",
        )
    if vehicle is None:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found.")
    if vehicle.owner_id != driver.user_id:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only reserve slots for your own registered vehicles.",
        )
    if not vehicle.is_active:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Inactive vehicles cannot be used to create a reservation.",
        )
    if slot.vehicle_type != vehicle.vehicle_type:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Slot {slot.slot_number} is for {slot.vehicle_type.value}s, "
                f"which does not match vehicle {vehicle.plate_normalized} ({vehicle.vehicle_type.value})."
            ),
        )

    existing_slot_claim = db.scalar(
        select(LiveClaim).where(LiveClaim.slot_id == slot.slot_id).with_for_update()
    )
    if existing_slot_claim is not None:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Slot {slot.slot_number} is already reserved or occupied. Please refresh availability.",
        )

    existing_vehicle_claim = db.scalar(
        select(LiveClaim).where(LiveClaim.vehicle_id == vehicle.vehicle_id).with_for_update()
    )
    if existing_vehicle_claim is not None:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Vehicle {vehicle.plate_normalized} already has a live reservation or parking session.",
        )

    hold_minutes = get_hold_minutes(db)
    expires_at = now + timedelta(minutes=hold_minutes)

    reservation = Reservation(
        reference=f"RES-TMP-{vehicle.vehicle_id}-{slot.slot_id}-{int(now.timestamp() * 1000000)}",
        user_id=driver.user_id,
        vehicle_id=vehicle.vehicle_id,
        slot_id=slot.slot_id,
        area_id=area.area_id,
        confirmed_at=now,
        expires_at=expires_at,
        status=ReservationStatus.CONFIRMED,
        closed_at=None,
        area_name_snapshot=area.name,
        area_location_snapshot=area.location,
        slot_number_snapshot=slot.slot_number,
        vehicle_plate_snapshot=vehicle.plate_normalized,
        vehicle_type_snapshot=vehicle.vehicle_type,
    )
    db.add(reservation)
    try:
        db.flush()
        reservation.reference = f"RES-{reservation.reservation_id:05d}"
        claim = LiveClaim(
            vehicle_id=vehicle.vehicle_id,
            slot_id=slot.slot_id,
            area_id=area.area_id,
            claim_type=ClaimType.RESERVATION,
            reservation_id=reservation.reservation_id,
            session_id=None,
            created_at=now,
        )
        db.add(claim)
        db.flush()
        create_notification_dedup(
            db,
            user_id=driver.user_id,
            event_key=f"reservation_confirmed:{reservation.reservation_id}",
            event_type=NotificationType.RESERVATION_CONFIRMED,
            message=(
                f"Reservation {reservation.reference} confirmed for {vehicle.plate_normalized} "
                f"at {area.name} (Slot {slot.slot_number}). Hold expires in {hold_minutes} minutes."
            ),
            created_at=now,
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not complete booking because the slot or vehicle was just claimed. Please refresh.",
        )

    db.refresh(reservation)
    return serialize_reservation(reservation, now)


def list_driver_reservations(db: Session, driver: User) -> list[ReservationOut]:
    now = utcnow()
    expire_due_reservations(db, now=now)
    rows = db.scalars(
        select(Reservation)
        .where(Reservation.user_id == driver.user_id)
        .order_by(Reservation.confirmed_at.desc(), Reservation.reservation_id.desc())
    ).all()
    return [serialize_reservation(r, now) for r in rows]


def get_reservation_by_id(db: Session, user: User, reservation_id: int) -> ReservationOut:
    now = utcnow()
    expire_due_reservations(db, now=now)
    res = db.get(Reservation, reservation_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reservation not found.")
    if user.role == UserRole.DRIVER and res.user_id != user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view this reservation.",
        )
    if user.role == UserRole.ATTENDANT:
        from app.api.deps import assert_attendant_assigned_area

        assert_attendant_assigned_area(db, user, res.area_id)
    return serialize_reservation(res, now)


def cancel_reservation(db: Session, driver: User, reservation_id: int) -> ReservationOut:
    now = utcnow()
    res = db.scalar(
        select(Reservation)
        .where(Reservation.reservation_id == reservation_id)
        .with_for_update()
    )
    if res is None:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reservation not found.")
    if res.user_id != driver.user_id:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only cancel your own reservations.",
        )

    if res.status == ReservationStatus.CONFIRMED and res.expires_at <= now:
        expire_due_reservations(db, now=now, commit=True)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This reservation has already expired and cannot be cancelled.",
        )

    if res.status != ReservationStatus.CONFIRMED:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Reservation cannot be cancelled because its status is '{res.status.value}'.",
        )

    res.status = ReservationStatus.CANCELLED
    res.closed_at = now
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
        user_id=driver.user_id,
        event_key=f"reservation_cancelled:{res.reservation_id}",
        event_type=NotificationType.RESERVATION_CANCELLED,
        message=(
            f"Reservation {res.reference} for {res.vehicle_plate_snapshot} "
            f"at {res.area_name_snapshot} (Slot {res.slot_number_snapshot}) was cancelled."
        ),
        created_at=now,
    )
    db.commit()
    db.refresh(res)
    return serialize_reservation(res, now)
