from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import assert_attendant_assigned_area
from app.clock import to_utc_iso, utcnow
from app.models.entities import (
    LiveClaim,
    NotificationType,
    ParkingSession,
    ParkingTicket,
    Payment,
    PaymentMethod,
    SessionStatus,
    User,
    UserRole,
    Vehicle,
)
from app.schemas.operations import TicketOut
from app.schemas.settlement import ReceiptOut
from app.security import calculate_parking_fee
from app.services.entry_service import serialize_session_ticket
from app.services.expiry_service import create_notification_dedup

PAYMENT_METHOD_LABELS = {
    PaymentMethod.CASH: "Cash",
    PaymentMethod.SIMULATED_DIGITAL: "Simulated Digital (Local Reference Only)",
    PaymentMethod.ZERO_FEE: "Zero Fee Settlement",
}


def freeze_checkout(db: Session, attendant: User, session_id: int) -> TicketOut:
    sess = db.scalar(
        select(ParkingSession)
        .where(ParkingSession.session_id == session_id)
        .with_for_update()
    )
    if sess is None:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parking session not found.")

    assert_attendant_assigned_area(db, attendant, sess.area_id)

    if sess.status == SessionStatus.COMPLETED:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This parking session is already completed.",
        )

    # Idempotent: repeated checkout returns the exact originally frozen checkout time and fee (FR-24 / IR-04)
    if sess.status == SessionStatus.AWAITING_PAYMENT:
        db.rollback()
        return serialize_session_ticket(db, sess)

    now = utcnow()
    elapsed_seconds = max(0, int((now - sess.entry_time).total_seconds()))
    billed_hours, fee_amount = calculate_parking_fee(elapsed_seconds, sess.hourly_rate_snapshot)

    sess.checkout_time = now
    sess.exit_operator_id = attendant.user_id
    sess.duration_seconds = elapsed_seconds
    sess.billed_hours = billed_hours
    sess.fee_amount = fee_amount
    sess.status = SessionStatus.AWAITING_PAYMENT
    # LiveClaim is intentionally retained so the slot remains Occupied until full payment!
    db.commit()
    db.refresh(sess)
    return serialize_session_ticket(db, sess)


def record_payment(
    db: Session,
    attendant: User,
    session_id: int,
    *,
    method: PaymentMethod,
    amount: Decimal,
    local_reference: str | None,
) -> ReceiptOut:
    sess = db.scalar(
        select(ParkingSession)
        .where(ParkingSession.session_id == session_id)
        .with_for_update()
    )
    if sess is None:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parking session not found.")

    assert_attendant_assigned_area(db, attendant, sess.area_id)

    if sess.status == SessionStatus.ACTIVE:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Confirm checkout first before recording payment.",
        )
    if sess.status == SessionStatus.COMPLETED:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Payment has already been recorded for this completed session.",
        )

    existing_payment = db.scalar(
        select(Payment).where(Payment.session_id == sess.session_id).with_for_update()
    )
    if existing_payment is not None:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Payment has already been recorded for this session.",
        )

    expected_fee = (sess.fee_amount or Decimal("0.00")).quantize(Decimal("0.01"))
    provided_amount = amount.quantize(Decimal("0.01"))
    if provided_amount != expected_fee:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Exact full payment of PKR {expected_fee} is required (received PKR {provided_amount}).",
        )

    clean_ref = local_reference.strip().upper() if local_reference and local_reference.strip() else None

    if expected_fee == Decimal("0.00"):
        if method == PaymentMethod.SIMULATED_DIGITAL:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Use 'zero_fee' (or cash PKR 0.00) to settle a zero-fee session.",
            )
        if clean_ref is not None:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Zero-fee settlement must not include a digital reference.",
            )
    else:
        if method == PaymentMethod.ZERO_FEE:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Zero-fee settlement is only permitted when the calculated fee is PKR 0.00.",
            )
        if method == PaymentMethod.SIMULATED_DIGITAL:
            if not clean_ref or len(clean_ref) < 3:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Simulated digital payment requires a unique local reference (at least 3 characters).",
                )
            dup_ref = db.scalar(select(Payment).where(Payment.local_reference == clean_ref))
            if dup_ref is not None:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Local reference '{clean_ref}' has already been used.",
                )
        else:
            clean_ref = None

    now = utcnow()
    payment = Payment(
        session_id=sess.session_id,
        recorded_by=attendant.user_id,
        amount=expected_fee,
        method=method,
        local_reference=clean_ref,
        paid_at=now,
    )
    db.add(payment)

    sess.status = SessionStatus.COMPLETED
    sess.completed_at = now

    claim = db.scalar(
        select(LiveClaim).where(LiveClaim.session_id == sess.session_id).with_for_update()
    )
    if claim is not None:
        db.delete(claim)

    vehicle = db.get(Vehicle, sess.vehicle_id)
    ticket = db.scalar(select(ParkingTicket).where(ParkingTicket.session_id == sess.session_id))
    ticket_ref = ticket.reference if ticket else f"SESS-{sess.session_id}"

    try:
        db.flush()
        if vehicle is not None and vehicle.owner_id is not None:
            create_notification_dedup(
                db,
                user_id=vehicle.owner_id,
                event_key=f"parking_completed:{sess.session_id}",
                event_type=NotificationType.PARKING_COMPLETED,
                message=(
                    f"Parking completed for {sess.vehicle_plate_snapshot} at {sess.area_name_snapshot} "
                    f"(Ticket {ticket_ref}). Paid PKR {expected_fee} via {PAYMENT_METHOD_LABELS[method]}."
                ),
                created_at=now,
            )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Payment conflict (duplicate payment or duplicate local reference). Slot remains occupied.",
        )
    except Exception:
        db.rollback()
        raise

    db.refresh(payment)
    db.refresh(sess)
    return _build_receipt(db, sess, payment, attendant.name)


def _build_receipt(
    db: Session, sess: ParkingSession, payment: Payment, operator_name: str | None = None
) -> ReceiptOut:
    ticket = sess.ticket or db.scalar(
        select(ParkingTicket).where(ParkingTicket.session_id == sess.session_id)
    )
    if operator_name is None:
        op = db.get(User, payment.recorded_by)
        operator_name = op.name if op else "Attendant"

    return ReceiptOut(
        payment_id=payment.payment_id,
        session_id=sess.session_id,
        ticket_reference=ticket.reference if ticket else f"SESS-{sess.session_id}",
        area_name=sess.area_name_snapshot,
        area_location=sess.area_location_snapshot,
        slot_number=sess.slot_number_snapshot,
        vehicle_plate=sess.vehicle_plate_snapshot,
        vehicle_type=sess.vehicle_type_snapshot,
        hourly_rate_snapshot=sess.hourly_rate_snapshot,
        entry_time=to_utc_iso(sess.entry_time) or "",
        checkout_time=to_utc_iso(sess.checkout_time) or "",
        duration_seconds=sess.duration_seconds or 0,
        billed_hours=sess.billed_hours or 0,
        fee_amount=sess.fee_amount or Decimal("0.00"),
        amount_paid=payment.amount,
        payment_method=payment.method,
        payment_method_label=PAYMENT_METHOD_LABELS[payment.method],
        local_reference=payment.local_reference,
        paid_at=to_utc_iso(payment.paid_at) or "",
        recorded_by_name=operator_name,
    )


def get_receipt_for_user(db: Session, user: User, session_id: int) -> ReceiptOut:
    sess = db.get(ParkingSession, session_id)
    if sess is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parking session not found.")

    if user.role == UserRole.DRIVER:
        vehicle = db.get(Vehicle, sess.vehicle_id)
        if vehicle is None or vehicle.owner_id != user.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to view this receipt.",
            )
    elif user.role == UserRole.ATTENDANT:
        assert_attendant_assigned_area(db, user, sess.area_id)

    payment = db.scalar(select(Payment).where(Payment.session_id == sess.session_id))
    if payment is None or sess.status != SessionStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Receipt is not available until full payment is completed.",
        )
    return _build_receipt(db, sess, payment)
