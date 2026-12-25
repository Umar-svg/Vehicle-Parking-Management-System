from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import assert_attendant_assigned_area, get_attendant_assigned_area_ids
from app.clock import to_utc_iso, utcnow
from app.models.entities import (
    ClaimType,
    LiveClaim,
    ParkingArea,
    ParkingSession,
    ParkingSlot,
    ParkingTicket,
    Reservation,
    ReservationStatus,
    SessionStatus,
    User,
    UserRole,
    Vehicle,
)
from app.schemas.inventory import SlotOut, VehicleOut
from app.schemas.operations import AttendantVehicleLookupResponse, TicketOut
from app.security import normalize_plate
from app.services.expiry_service import expire_due_reservations
from app.services.inventory_service import get_current_rate_row
from app.services.reservation_service import serialize_reservation


def serialize_session_ticket(db: Session, sess: ParkingSession) -> TicketOut:
    ticket = sess.ticket or db.scalar(
        select(ParkingTicket).where(ParkingTicket.session_id == sess.session_id)
    )
    payment = sess.payment
    res_ref = sess.reservation.reference if sess.reservation else None
    if res_ref is None and sess.reservation_id is not None:
        r = db.get(Reservation, sess.reservation_id)
        res_ref = r.reference if r else None

    return TicketOut(
        ticket_id=ticket.ticket_id if ticket else 0,
        session_id=sess.session_id,
        reference=ticket.reference if ticket else f"SESS-{sess.session_id}",
        issued_at=to_utc_iso(ticket.issued_at if ticket else sess.entry_time) or "",
        area_id=sess.area_id,
        area_name=sess.area_name_snapshot,
        area_location=sess.area_location_snapshot,
        slot_number=sess.slot_number_snapshot,
        vehicle_plate=sess.vehicle_plate_snapshot,
        vehicle_type=sess.vehicle_type_snapshot,
        hourly_rate_snapshot=sess.hourly_rate_snapshot,
        entry_time=to_utc_iso(sess.entry_time) or "",
        checkout_time=to_utc_iso(sess.checkout_time),
        duration_seconds=sess.duration_seconds,
        billed_hours=sess.billed_hours,
        fee_amount=sess.fee_amount,
        status=sess.status,
        reservation_reference=res_ref,
        payment_method=payment.method.value if payment else None,
        payment_amount=payment.amount if payment else None,
        payment_local_reference=payment.local_reference if payment else None,
        paid_at=to_utc_iso(payment.paid_at) if payment else None,
    )


def lookup_vehicle_for_entry(
    db: Session, attendant: User, *, raw_plate: str, area_id: int
) -> AttendantVehicleLookupResponse:
    assert_attendant_assigned_area(db, attendant, area_id)
    area = db.get(ParkingArea, area_id)
    if area is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parking area not found.")

    now = utcnow()
    expire_due_reservations(db, now=now)

    norm = normalize_plate(raw_plate)
    if len(norm) < 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Enter at least 2 alphanumeric characters for the registration plate.",
        )

    vehicle = db.scalar(select(Vehicle).where(Vehicle.plate_normalized == norm))
    if vehicle is None:
        return AttendantVehicleLookupResponse(
            found=False,
            normalized_plate=norm,
            can_register_walkin=area.is_active,
            can_check_in=False,
            conflict_reason=None if area.is_active else "Selected parking area is inactive.",
            server_time_utc=to_utc_iso(now) or "",
        )

    claim = db.scalar(select(LiveClaim).where(LiveClaim.vehicle_id == vehicle.vehicle_id))
    v_out = VehicleOut(
        vehicle_id=vehicle.vehicle_id,
        owner_id=vehicle.owner_id,
        plate_display=vehicle.plate_display,
        plate_normalized=vehicle.plate_normalized,
        vehicle_type=vehicle.vehicle_type,
        is_active=vehicle.is_active,
        has_live_claim=claim is not None,
        created_at=to_utc_iso(vehicle.created_at) or "",
    )

    if not area.is_active:
        return AttendantVehicleLookupResponse(
            found=True,
            normalized_plate=norm,
            vehicle=v_out,
            can_check_in=False,
            conflict_reason="Selected parking area is inactive.",
            server_time_utc=to_utc_iso(now) or "",
        )

    if not vehicle.is_active:
        return AttendantVehicleLookupResponse(
            found=True,
            normalized_plate=norm,
            vehicle=v_out,
            can_check_in=False,
            conflict_reason="This vehicle is inactive and cannot enter.",
            server_time_utc=to_utc_iso(now) or "",
        )

    if claim is not None:
        if claim.claim_type == ClaimType.SESSION and claim.session_id is not None:
            sess = db.get(ParkingSession, claim.session_id)
            tkt = db.scalar(
                select(ParkingTicket).where(ParkingTicket.session_id == claim.session_id)
            )
            area_label = sess.area_name_snapshot if sess else "another area"
            return AttendantVehicleLookupResponse(
                found=True,
                normalized_plate=norm,
                vehicle=v_out,
                active_session_id=claim.session_id,
                active_ticket_reference=tkt.reference if tkt else None,
                can_check_in=False,
                conflict_reason=f"Vehicle already has a live parking session at {area_label}.",
                server_time_utc=to_utc_iso(now) or "",
            )

        if claim.claim_type == ClaimType.RESERVATION and claim.reservation_id is not None:
            res = db.get(Reservation, claim.reservation_id)
            if res is not None and res.status == ReservationStatus.CONFIRMED and res.expires_at > now:
                res_out = serialize_reservation(res, now)
                if res.area_id == area_id:
                    return AttendantVehicleLookupResponse(
                        found=True,
                        normalized_plate=norm,
                        vehicle=v_out,
                        matching_reservation=res_out,
                        can_check_in=True,
                        server_time_utc=to_utc_iso(now) or "",
                    )
                return AttendantVehicleLookupResponse(
                    found=True,
                    normalized_plate=norm,
                    vehicle=v_out,
                    other_area_reservation=res_out,
                    can_check_in=False,
                    conflict_reason=(
                        f"Vehicle has an active reservation ({res.reference}) in "
                        f"'{res.area_name_snapshot}' and cannot enter as a walk-in here."
                    ),
                    server_time_utc=to_utc_iso(now) or "",
                )

    # No live claim -> find compatible available slots in this area
    claimed_slot_ids = set(
        db.scalars(select(LiveClaim.slot_id).where(LiveClaim.area_id == area_id)).all()
    )
    slots = db.scalars(
        select(ParkingSlot)
        .where(
            ParkingSlot.area_id == area_id,
            ParkingSlot.vehicle_type == vehicle.vehicle_type,
            ParkingSlot.is_active.is_(True),
        )
        .order_by(ParkingSlot.slot_number.asc())
    ).all()
    avail_slots = [
        SlotOut(
            slot_id=s.slot_id,
            area_id=s.area_id,
            slot_number=s.slot_number,
            vehicle_type=s.vehicle_type,
            is_active=s.is_active,
            status="available",
        )
        for s in slots
        if s.slot_id not in claimed_slot_ids
    ]

    return AttendantVehicleLookupResponse(
        found=True,
        normalized_plate=norm,
        vehicle=v_out,
        can_check_in=len(avail_slots) > 0,
        conflict_reason=None if avail_slots else f"No available {vehicle.vehicle_type.value} slots in this area.",
        compatible_available_slots=avail_slots,
        server_time_utc=to_utc_iso(now) or "",
    )


def create_entry(
    db: Session,
    attendant: User,
    *,
    area_id: int,
    vehicle_id: int,
    slot_id: int | None,
) -> TicketOut:
    assert_attendant_assigned_area(db, attendant, area_id)

    # Consistent lock ordering: parking_areas -> expire due -> parking_slots -> vehicles
    area = db.scalar(
        select(ParkingArea).where(ParkingArea.area_id == area_id).with_for_update()
    )
    if area is None or not area.is_active:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Parking area is not active.",
        )

    now = utcnow()
    expire_due_reservations(db, now=now, commit=False)

    # Check if vehicle has an existing live reservation to know which slot to lock first
    existing_claim_preview = db.scalar(
        select(LiveClaim).where(LiveClaim.vehicle_id == vehicle_id)
    )
    target_slot_id = slot_id
    if (
        existing_claim_preview is not None
        and existing_claim_preview.claim_type == ClaimType.RESERVATION
        and existing_claim_preview.area_id == area_id
    ):
        if target_slot_id is None:
            target_slot_id = existing_claim_preview.slot_id
        elif target_slot_id != existing_claim_preview.slot_id:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Vehicle has a confirmed reservation in this area and must check into its reserved slot.",
            )

    if target_slot_id is None:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Please select an available compatible slot for walk-in entry.",
        )

    slot = db.scalar(
        select(ParkingSlot).where(ParkingSlot.slot_id == target_slot_id).with_for_update()
    )
    vehicle = db.scalar(
        select(Vehicle).where(Vehicle.vehicle_id == vehicle_id).with_for_update()
    )

    if slot is None or slot.area_id != area_id:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected slot does not belong to this parking area.",
        )
    if not slot.is_active:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Slot {slot.slot_number} is inactive and cannot be assigned.",
        )
    if vehicle is None:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found.")
    if not vehicle.is_active:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Inactive vehicles cannot enter.",
        )
    if slot.vehicle_type != vehicle.vehicle_type:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Incompatible slot type: slot {slot.slot_number} is for {slot.vehicle_type.value}s "
                f"but vehicle {vehicle.plate_normalized} is a {vehicle.vehicle_type.value}."
            ),
        )

    vehicle_claim = db.scalar(
        select(LiveClaim).where(LiveClaim.vehicle_id == vehicle.vehicle_id).with_for_update()
    )
    slot_claim = db.scalar(
        select(LiveClaim).where(LiveClaim.slot_id == slot.slot_id).with_for_update()
    )

    consumed_reservation: Reservation | None = None

    if vehicle_claim is not None:
        if vehicle_claim.claim_type == ClaimType.SESSION:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Vehicle already has an active parking session.",
            )
        # vehicle_claim is a reservation
        res = db.scalar(
            select(Reservation)
            .where(Reservation.reservation_id == vehicle_claim.reservation_id)
            .with_for_update()
        )
        if res is None or res.status != ReservationStatus.CONFIRMED or res.expires_at <= now:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Reservation is no longer valid. Please refresh and retry.",
            )
        if res.area_id != area_id:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Vehicle has an active reservation ({res.reference}) in another area "
                    f"('{res.area_name_snapshot}') and cannot check in here."
                ),
            )
        if res.slot_id != slot.slot_id:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Vehicle must check into its reserved slot ({res.slot_number_snapshot}).",
            )
        consumed_reservation = res
    else:
        # Walk-in entry: slot must NOT have any live claim (occupied or reserved for another vehicle)
        if slot_claim is not None:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Slot {slot.slot_number} is already reserved or occupied.",
            )

    rate_row = get_current_rate_row(db, area_id)

    sess = ParkingSession(
        vehicle_id=vehicle.vehicle_id,
        slot_id=slot.slot_id,
        area_id=area.area_id,
        rate_id=rate_row.rate_id,
        reservation_id=consumed_reservation.reservation_id if consumed_reservation else None,
        entry_operator_id=attendant.user_id,
        exit_operator_id=None,
        entry_time=now,
        checkout_time=None,
        hourly_rate_snapshot=rate_row.hourly_rate,
        area_name_snapshot=area.name,
        area_location_snapshot=area.location,
        slot_number_snapshot=slot.slot_number,
        vehicle_plate_snapshot=vehicle.plate_normalized,
        vehicle_type_snapshot=vehicle.vehicle_type,
        status=SessionStatus.ACTIVE,
    )
    db.add(sess)
    try:
        db.flush()
        ticket = ParkingTicket(
            session_id=sess.session_id,
            reference=f"TKT-{sess.session_id:05d}",
            issued_at=now,
        )
        db.add(ticket)

        if consumed_reservation is not None and vehicle_claim is not None:
            consumed_reservation.status = ReservationStatus.CONSUMED
            consumed_reservation.closed_at = now
            # Transfer the live claim atomically from reservation -> session
            vehicle_claim.claim_type = ClaimType.SESSION
            vehicle_claim.reservation_id = None
            vehicle_claim.session_id = sess.session_id
        else:
            db.add(
                LiveClaim(
                    vehicle_id=vehicle.vehicle_id,
                    slot_id=slot.slot_id,
                    area_id=area.area_id,
                    claim_type=ClaimType.SESSION,
                    reservation_id=None,
                    session_id=sess.session_id,
                    created_at=now,
                )
            )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Entry conflict detected (slot or vehicle already claimed). No ticket was issued.",
        )

    db.refresh(sess)
    return serialize_session_ticket(db, sess)


def _assert_session_access(db: Session, user: User, sess: ParkingSession) -> None:
    if user.role == UserRole.ADMIN:
        return
    if user.role == UserRole.ATTENDANT:
        assert_attendant_assigned_area(db, user, sess.area_id)
        return
    if user.role == UserRole.DRIVER:
        vehicle = db.get(Vehicle, sess.vehicle_id)
        if vehicle is None or vehicle.owner_id != user.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to view this parking session or ticket.",
            )


def get_session_for_user(db: Session, user: User, session_id: int) -> TicketOut:
    sess = db.get(ParkingSession, session_id)
    if sess is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parking session not found.")
    _assert_session_access(db, user, sess)
    return serialize_session_ticket(db, sess)


def get_ticket_by_reference(db: Session, user: User, reference: str) -> TicketOut:
    ref_clean = reference.strip().upper()
    ticket = db.scalar(select(ParkingTicket).where(ParkingTicket.reference == ref_clean))
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found.")
    sess = db.get(ParkingSession, ticket.session_id)
    if sess is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parking session not found.")
    _assert_session_access(db, user, sess)
    return serialize_session_ticket(db, sess)


def lookup_sessions_for_user(
    db: Session,
    user: User,
    *,
    q: str | None = None,
    live_only: bool = True,
    area_id: int | None = None,
) -> list[TicketOut]:
    stmt = select(ParkingSession).outerjoin(
        ParkingTicket, ParkingTicket.session_id == ParkingSession.session_id
    )
    if live_only:
        stmt = stmt.where(
            ParkingSession.status.in_([SessionStatus.ACTIVE, SessionStatus.AWAITING_PAYMENT])
        )

    if user.role == UserRole.DRIVER:
        owned_vids = list(
            db.scalars(select(Vehicle.vehicle_id).where(Vehicle.owner_id == user.user_id)).all()
        )
        if not owned_vids:
            return []
        stmt = stmt.where(ParkingSession.vehicle_id.in_(owned_vids))
    elif user.role == UserRole.ATTENDANT:
        assigned = get_attendant_assigned_area_ids(db, user.user_id)
        if not assigned:
            return []
        if area_id is not None:
            if area_id not in assigned:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You are not assigned to this parking area.",
                )
            stmt = stmt.where(ParkingSession.area_id == area_id)
        else:
            stmt = stmt.where(ParkingSession.area_id.in_(assigned))
    elif area_id is not None:
        stmt = stmt.where(ParkingSession.area_id == area_id)

    if q and q.strip():
        raw = q.strip().upper()
        norm = normalize_plate(raw)
        stmt = stmt.where(
            or_(
                ParkingTicket.reference.ilike(f"%{raw}%"),
                ParkingSession.vehicle_plate_snapshot.ilike(f"%{norm}%"),
            )
        )

    rows = db.scalars(
        stmt.order_by(ParkingSession.entry_time.desc(), ParkingSession.session_id.desc()).limit(100)
    ).all()
    return [serialize_session_ticket(db, s) for s in rows]
