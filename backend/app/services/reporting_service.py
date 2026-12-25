import csv
import io
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_attendant_assigned_area_ids
from app.clock import get_display_tz, local_day_bounds_utc, to_utc_iso, utcnow
from app.config import settings
from app.models.entities import (
    Notification,
    ParkingArea,
    ParkingSession,
    ParkingTicket,
    Payment,
    PaymentMethod,
    Reservation,
    ReservationStatus,
    SessionStatus,
    Setting,
    User,
    Vehicle,
)
from app.schemas.inventory import SlotCountsOut
from app.schemas.operations import ReservationOut, TicketOut
from app.schemas.settlement import (
    AdminDashboardResponse,
    AdminReportResponse,
    AreaReportRow,
    AttendantDashboardResponse,
    AttendantDashboardSummary,
    NotificationOut,
    NotificationsListResponse,
    PaymentRecordOut,
    SettingsOut,
)
from app.security import normalize_plate
from app.services.auth_service import serialize_user
from app.services.checkout_service import PAYMENT_METHOD_LABELS
from app.services.entry_service import lookup_sessions_for_user, serialize_session_ticket
from app.services.expiry_service import expire_due_reservations
from app.services.inventory_service import list_areas_for_user
from app.services.reservation_service import get_hold_minutes, serialize_reservation


def _today_local_str() -> str:
    now_utc = utcnow().replace(tzinfo=timezone.utc)
    return now_utc.astimezone(get_display_tz()).strftime("%Y-%m-%d")


def _parse_date_bounds(date_from: str, date_to: str) -> tuple[datetime, datetime]:
    try:
        start_utc, _ = local_day_bounds_utc(date_from)
        _, end_utc = local_day_bounds_utc(date_to)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Dates must be formatted as YYYY-MM-DD.",
        )
    if end_utc <= start_utc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="'date_to' must be on or after 'date_from'.",
        )
    return start_utc, end_utc


def list_driver_history(db: Session, driver: User) -> list[TicketOut]:
    owned_vids = list(
        db.scalars(select(Vehicle.vehicle_id).where(Vehicle.owner_id == driver.user_id)).all()
    )
    if not owned_vids:
        return []
    rows = db.scalars(
        select(ParkingSession)
        .where(ParkingSession.vehicle_id.in_(owned_vids))
        .order_by(ParkingSession.entry_time.desc(), ParkingSession.session_id.desc())
        .limit(200)
    ).all()
    return [serialize_session_ticket(db, s) for s in rows]


def list_attendant_activity(db: Session, attendant: User) -> list[TicketOut]:
    assigned_ids = get_attendant_assigned_area_ids(db, attendant.user_id)
    if not assigned_ids:
        return []
    rows = db.scalars(
        select(ParkingSession)
        .outerjoin(Payment, Payment.session_id == ParkingSession.session_id)
        .where(
            ParkingSession.area_id.in_(assigned_ids),
            or_(
                ParkingSession.entry_operator_id == attendant.user_id,
                ParkingSession.exit_operator_id == attendant.user_id,
                Payment.recorded_by == attendant.user_id,
            ),
        )
        .order_by(ParkingSession.entry_time.desc(), ParkingSession.session_id.desc())
        .limit(200)
    ).all()
    return [serialize_session_ticket(db, s) for s in rows]


def get_attendant_dashboard(db: Session, attendant: User) -> AttendantDashboardResponse:
    assigned_areas = list_areas_for_user(db, attendant)
    live_sessions = lookup_sessions_for_user(db, attendant, live_only=True)
    active_sessions = [s for s in live_sessions if s.status == SessionStatus.ACTIVE]
    awaiting_sessions = [s for s in live_sessions if s.status == SessionStatus.AWAITING_PAYMENT]
    my_activity = list_attendant_activity(db, attendant)
    my_completed = sum(1 for s in my_activity if s.status == SessionStatus.COMPLETED)

    summary = AttendantDashboardSummary(
        assigned_area_count=len(assigned_areas),
        available_slots_total=sum(a.counts.available for a in assigned_areas),
        reserved_slots_total=sum(a.counts.reserved for a in assigned_areas),
        occupied_slots_total=sum(a.counts.occupied for a in assigned_areas),
        active_sessions_count=len(active_sessions),
        awaiting_payment_count=len(awaiting_sessions),
        my_activity_count=len(my_activity),
        my_completed_count=my_completed,
    )

    return AttendantDashboardResponse(
        attendant=serialize_user(db, attendant),
        summary=summary,
        assigned_areas=assigned_areas,
        active_sessions=active_sessions,
        awaiting_payment_sessions=awaiting_sessions,
        recent_activity=my_activity[:10],
        server_time_utc=to_utc_iso(utcnow()) or "",
    )


def list_driver_notifications(db: Session, driver: User) -> NotificationsListResponse:
    expire_due_reservations(db)
    rows = db.scalars(
        select(Notification)
        .where(Notification.user_id == driver.user_id)
        .order_by(Notification.created_at.desc(), Notification.notice_id.desc())
        .limit(100)
    ).all()
    unread = sum(1 for n in rows if not n.is_read)
    return NotificationsListResponse(
        unread_count=unread,
        items=[
            NotificationOut(
                notice_id=n.notice_id,
                event_type=n.event_type,
                message=n.message,
                is_read=n.is_read,
                created_at=to_utc_iso(n.created_at) or "",
                read_at=to_utc_iso(n.read_at),
            )
            for n in rows
        ],
    )


def mark_notification_read(db: Session, driver: User, notice_id: int) -> NotificationOut:
    notice = db.get(Notification, notice_id)
    if notice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    if notice.user_id != driver.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only mark your own notifications as read.",
        )
    if not notice.is_read:
        notice.is_read = True
        notice.read_at = utcnow()
        db.commit()
        db.refresh(notice)
    return NotificationOut(
        notice_id=notice.notice_id,
        event_type=notice.event_type,
        message=notice.message,
        is_read=notice.is_read,
        created_at=to_utc_iso(notice.created_at) or "",
        read_at=to_utc_iso(notice.read_at),
    )


def mark_all_notifications_read(db: Session, driver: User) -> int:
    now = utcnow()
    rows = db.scalars(
        select(Notification).where(
            Notification.user_id == driver.user_id,
            Notification.is_read.is_(False),
        )
    ).all()
    for n in rows:
        n.is_read = True
        n.read_at = now
    db.commit()
    return len(rows)


def get_admin_settings(db: Session) -> SettingsOut:
    return SettingsOut(
        reservation_hold_minutes=get_hold_minutes(db),
        display_timezone=settings.display_timezone,
        session_idle_timeout_minutes=settings.session_idle_timeout_minutes,
    )


def update_hold_minutes(db: Session, admin: User, hold_minutes: int) -> SettingsOut:
    if hold_minutes < 5 or hold_minutes > 60:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Reservation hold duration must be between 5 and 60 minutes.",
        )
    now = utcnow()
    row = db.get(Setting, "reservation_hold_minutes")
    if row is None:
        row = Setting(
            setting_key="reservation_hold_minutes",
            setting_value=str(hold_minutes),
            updated_at=now,
            updated_by=admin.user_id,
        )
        db.add(row)
    else:
        row.setting_value = str(hold_minutes)
        row.updated_at = now
        row.updated_by = admin.user_id
    db.commit()
    return get_admin_settings(db)


def _aggregate_slot_counts(areas) -> SlotCountsOut:
    return SlotCountsOut(
        total=sum(a.counts.total for a in areas),
        available=sum(a.counts.available for a in areas),
        reserved=sum(a.counts.reserved for a in areas),
        occupied=sum(a.counts.occupied for a in areas),
        inactive=sum(a.counts.inactive for a in areas),
        available_car=sum(a.counts.available_car for a in areas),
        available_motorcycle=sum(a.counts.available_motorcycle for a in areas),
    )


def get_admin_dashboard(
    db: Session, admin: User, *, selected_date: str | None = None
) -> AdminDashboardResponse:
    date_str = selected_date or _today_local_str()
    try:
        utc_start, utc_end = local_day_bounds_utc(date_str)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Date must be formatted as YYYY-MM-DD.",
        )

    areas = list_areas_for_user(db, admin)
    totals = _aggregate_slot_counts(areas)

    live_count = (
        db.scalar(
            select(func.count(ParkingSession.session_id)).where(
                ParkingSession.status.in_([SessionStatus.ACTIVE, SessionStatus.AWAITING_PAYMENT])
            )
        )
        or 0
    )
    awaiting_count = (
        db.scalar(
            select(func.count(ParkingSession.session_id)).where(
                ParkingSession.status == SessionStatus.AWAITING_PAYMENT
            )
        )
        or 0
    )

    rev_row = db.execute(
        select(
            func.coalesce(func.sum(Payment.amount), Decimal("0.00")),
            func.count(Payment.payment_id),
        ).where(Payment.paid_at >= utc_start, Payment.paid_at < utc_end)
    ).one()

    return AdminDashboardResponse(
        selected_date=date_str,
        display_timezone=settings.display_timezone,
        slot_totals=totals,
        live_sessions_count=int(live_count),
        awaiting_payment_count=int(awaiting_count),
        paid_revenue_for_date=Decimal(rev_row[0]).quantize(Decimal("0.01")),
        paid_transactions_for_date=int(rev_row[1]),
        areas=areas,
        server_time_utc=to_utc_iso(utcnow()) or "",
    )


def search_admin_records(
    db: Session,
    *,
    record_type: str,
    area_id: int | None = None,
    status_filter: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    q: str | None = None,
) -> list[TicketOut] | list[ReservationOut] | list[PaymentRecordOut]:
    expire_due_reservations(db)
    utc_start: datetime | None = None
    utc_end: datetime | None = None
    if date_from or date_to:
        d_from = date_from or date_to
        d_to = date_to or date_from
        assert d_from is not None and d_to is not None
        utc_start, utc_end = _parse_date_bounds(d_from, d_to)

    if record_type == "sessions":
        stmt = select(ParkingSession).outerjoin(
            ParkingTicket, ParkingTicket.session_id == ParkingSession.session_id
        )
        if area_id is not None:
            stmt = stmt.where(ParkingSession.area_id == area_id)
        if status_filter:
            try:
                stmt = stmt.where(ParkingSession.status == SessionStatus(status_filter))
            except ValueError:
                raise HTTPException(status_code=422, detail="Invalid session status filter.")
        if utc_start is not None and utc_end is not None:
            stmt = stmt.where(
                ParkingSession.entry_time >= utc_start, ParkingSession.entry_time < utc_end
            )
        if q and q.strip():
            raw = q.strip().upper()
            norm = normalize_plate(raw)
            stmt = stmt.where(
                or_(
                    ParkingTicket.reference.ilike(f"%{raw}%"),
                    ParkingSession.vehicle_plate_snapshot.ilike(f"%{norm}%"),
                    ParkingSession.area_name_snapshot.ilike(f"%{raw}%"),
                )
            )
        rows = db.scalars(
            stmt.order_by(ParkingSession.entry_time.desc(), ParkingSession.session_id.desc()).limit(250)
        ).all()
        return [serialize_session_ticket(db, s) for s in rows]

    if record_type == "reservations":
        now = utcnow()
        stmt = select(Reservation)
        if area_id is not None:
            stmt = stmt.where(Reservation.area_id == area_id)
        if status_filter:
            try:
                stmt = stmt.where(Reservation.status == ReservationStatus(status_filter))
            except ValueError:
                raise HTTPException(status_code=422, detail="Invalid reservation status filter.")
        if utc_start is not None and utc_end is not None:
            stmt = stmt.where(
                Reservation.confirmed_at >= utc_start, Reservation.confirmed_at < utc_end
            )
        if q and q.strip():
            raw = q.strip().upper()
            norm = normalize_plate(raw)
            stmt = stmt.where(
                or_(
                    Reservation.reference.ilike(f"%{raw}%"),
                    Reservation.vehicle_plate_snapshot.ilike(f"%{norm}%"),
                    Reservation.area_name_snapshot.ilike(f"%{raw}%"),
                )
            )
        rows = db.scalars(
            stmt.order_by(Reservation.confirmed_at.desc(), Reservation.reservation_id.desc()).limit(250)
        ).all()
        return [serialize_reservation(r, now) for r in rows]

    if record_type == "payments":
        stmt = (
            select(Payment, ParkingSession, ParkingTicket, User)
            .join(ParkingSession, ParkingSession.session_id == Payment.session_id)
            .outerjoin(ParkingTicket, ParkingTicket.session_id == ParkingSession.session_id)
            .join(User, User.user_id == Payment.recorded_by)
        )
        if area_id is not None:
            stmt = stmt.where(ParkingSession.area_id == area_id)
        if status_filter:
            try:
                stmt = stmt.where(Payment.method == PaymentMethod(status_filter))
            except ValueError:
                raise HTTPException(status_code=422, detail="Invalid payment method filter.")
        if utc_start is not None and utc_end is not None:
            stmt = stmt.where(Payment.paid_at >= utc_start, Payment.paid_at < utc_end)
        if q and q.strip():
            raw = q.strip().upper()
            norm = normalize_plate(raw)
            stmt = stmt.where(
                or_(
                    ParkingTicket.reference.ilike(f"%{raw}%"),
                    ParkingSession.vehicle_plate_snapshot.ilike(f"%{norm}%"),
                    Payment.local_reference.ilike(f"%{raw}%"),
                )
            )
        rows = db.execute(
            stmt.order_by(Payment.paid_at.desc(), Payment.payment_id.desc()).limit(250)
        ).all()
        return [
            PaymentRecordOut(
                payment_id=p.payment_id,
                session_id=s.session_id,
                ticket_reference=t.reference if t else f"SESS-{s.session_id}",
                area_id=s.area_id,
                area_name=s.area_name_snapshot,
                slot_number=s.slot_number_snapshot,
                vehicle_plate=s.vehicle_plate_snapshot,
                amount=p.amount,
                method=p.method,
                method_label=PAYMENT_METHOD_LABELS[p.method],
                local_reference=p.local_reference,
                paid_at=to_utc_iso(p.paid_at) or "",
                recorded_by_name=u.name,
            )
            for p, s, t, u in rows
        ]

    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail="record_type must be one of: sessions, reservations, payments.",
    )


def generate_admin_report(
    db: Session,
    admin: User,
    *,
    date_from: str | None = None,
    date_to: str | None = None,
    area_id: int | None = None,
) -> AdminReportResponse:
    today = _today_local_str()
    d_from = date_from or today
    d_to = date_to or d_from
    utc_start, utc_end = _parse_date_bounds(d_from, d_to)

    areas = list_areas_for_user(db, admin)
    if area_id is not None:
        areas = [a for a in areas if a.area_id == area_id]
        if not areas:
            raise HTTPException(status_code=404, detail="Parking area not found.")

    live_totals = _aggregate_slot_counts(areas)
    active_capacity = live_totals.available + live_totals.reserved + live_totals.occupied
    occupancy_pct = (
        round(((live_totals.reserved + live_totals.occupied) / active_capacity) * 100.0, 1)
        if active_capacity > 0
        else 0.0
    )

    entries_stmt = select(ParkingSession.area_id, func.count(ParkingSession.session_id)).where(
        ParkingSession.entry_time >= utc_start,
        ParkingSession.entry_time < utc_end,
    )
    comp_stmt = select(ParkingSession.area_id, func.count(ParkingSession.session_id)).where(
        ParkingSession.status == SessionStatus.COMPLETED,
        ParkingSession.completed_at >= utc_start,
        ParkingSession.completed_at < utc_end,
    )
    pay_stmt = (
        select(
            ParkingSession.area_id,
            Payment.method,
            func.coalesce(func.sum(Payment.amount), Decimal("0.00")),
            func.count(Payment.payment_id),
        )
        .join(ParkingSession, ParkingSession.session_id == Payment.session_id)
        .where(Payment.paid_at >= utc_start, Payment.paid_at < utc_end)
    )
    if area_id is not None:
        entries_stmt = entries_stmt.where(ParkingSession.area_id == area_id)
        comp_stmt = comp_stmt.where(ParkingSession.area_id == area_id)
        pay_stmt = pay_stmt.where(ParkingSession.area_id == area_id)

    entries_by_area = {
        aid: int(cnt)
        for aid, cnt in db.execute(entries_stmt.group_by(ParkingSession.area_id)).all()
    }
    comp_by_area = {
        aid: int(cnt)
        for aid, cnt in db.execute(comp_stmt.group_by(ParkingSession.area_id)).all()
    }

    rev_by_area: dict[int, Decimal] = {}
    cash_total = Decimal("0.00")
    digital_total = Decimal("0.00")
    zero_count = 0
    paid_tx_count = 0

    for aid, method, amount_sum, tx_cnt in db.execute(
        pay_stmt.group_by(ParkingSession.area_id, Payment.method)
    ).all():
        amt = Decimal(amount_sum).quantize(Decimal("0.01"))
        cnt = int(tx_cnt)
        rev_by_area[aid] = rev_by_area.get(aid, Decimal("0.00")) + amt
        paid_tx_count += cnt
        if method == PaymentMethod.CASH:
            cash_total += amt
        elif method == PaymentMethod.SIMULATED_DIGITAL:
            digital_total += amt
        elif method == PaymentMethod.ZERO_FEE:
            zero_count += cnt

    by_area_rows = [
        AreaReportRow(
            area_id=a.area_id,
            area_name=a.name,
            is_active=a.is_active,
            entries_count=entries_by_area.get(a.area_id, 0),
            completions_count=comp_by_area.get(a.area_id, 0),
            paid_revenue=rev_by_area.get(a.area_id, Decimal("0.00")).quantize(Decimal("0.01")),
            current_available=a.counts.available,
            current_reserved=a.counts.reserved,
            current_occupied=a.counts.occupied,
            current_inactive=a.counts.inactive,
        )
        for a in areas
    ]

    return AdminReportResponse(
        date_from=d_from,
        date_to=d_to,
        display_timezone=settings.display_timezone,
        area_id=area_id,
        entries_count=sum(r.entries_count for r in by_area_rows),
        completions_count=sum(r.completions_count for r in by_area_rows),
        paid_transactions_count=paid_tx_count,
        paid_revenue_total=(cash_total + digital_total).quantize(Decimal("0.01")),
        cash_revenue=cash_total.quantize(Decimal("0.01")),
        simulated_digital_revenue=digital_total.quantize(Decimal("0.01")),
        zero_fee_count=zero_count,
        current_live_occupancy=live_totals,
        occupancy_percent=occupancy_pct,
        by_area=by_area_rows,
        generated_at_utc=to_utc_iso(utcnow()) or "",
    )


def _csv_safe(val: object) -> str:
    s = str(val)
    if s and s[0] in ("=", "+", "-", "@"):
        return "'" + s
    return s


def export_report_csv(report: AdminReportResponse) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Date From",
            "Date To",
            "Area",
            "Area Active",
            "Entries (Period)",
            "Completions (Period)",
            "Paid Revenue PKR (Period)",
            "Live Available",
            "Live Reserved",
            "Live Occupied",
            "Live Inactive",
        ]
    )
    for row in report.by_area:
        writer.writerow(
            [
                report.date_from,
                report.date_to,
                _csv_safe(row.area_name),
                "Yes" if row.is_active else "No",
                row.entries_count,
                row.completions_count,
                f"{row.paid_revenue:.2f}",
                row.current_available,
                row.current_reserved,
                row.current_occupied,
                row.current_inactive,
            ]
        )
    return buf.getvalue()
