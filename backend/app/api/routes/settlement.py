from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, require_roles
from app.database import get_db
from app.models.entities import UserRole
from app.schemas.common import MessageResponse
from app.schemas.operations import ReservationOut, TicketOut
from app.schemas.settlement import (
    AdminDashboardResponse,
    AdminReportResponse,
    AttendantDashboardResponse,
    HoldMinutesUpdateRequest,
    NotificationOut,
    NotificationsListResponse,
    PaymentCreateRequest,
    PaymentRecordOut,
    ReceiptOut,
    SettingsOut,
)
from app.services import checkout_service, reporting_service

router = APIRouter(tags=["settlement-and-reporting"])


@router.post("/sessions/{session_id}/checkout", response_model=TicketOut)
def checkout_session(
    session_id: int,
    ctx: AuthContext = Depends(require_roles(UserRole.ATTENDANT)),
    db: Session = Depends(get_db),
) -> TicketOut:
    return checkout_service.freeze_checkout(db, ctx.user, session_id)


@router.post("/sessions/{session_id}/payments", response_model=ReceiptOut, status_code=201)
def record_session_payment(
    session_id: int,
    payload: PaymentCreateRequest,
    ctx: AuthContext = Depends(require_roles(UserRole.ATTENDANT)),
    db: Session = Depends(get_db),
) -> ReceiptOut:
    return checkout_service.record_payment(
        db,
        ctx.user,
        session_id,
        method=payload.method,
        amount=payload.amount,
        local_reference=payload.local_reference,
    )


@router.get("/sessions/{session_id}/receipt", response_model=ReceiptOut)
def get_session_receipt(
    session_id: int,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> ReceiptOut:
    return checkout_service.get_receipt_for_user(db, ctx.user, session_id)


@router.get("/driver/history", response_model=list[TicketOut])
def driver_history(
    ctx: AuthContext = Depends(require_roles(UserRole.DRIVER)),
    db: Session = Depends(get_db),
) -> list[TicketOut]:
    return reporting_service.list_driver_history(db, ctx.user)


@router.get("/attendant/dashboard", response_model=AttendantDashboardResponse)
def attendant_dashboard(
    ctx: AuthContext = Depends(require_roles(UserRole.ATTENDANT)),
    db: Session = Depends(get_db),
) -> AttendantDashboardResponse:
    return reporting_service.get_attendant_dashboard(db, ctx.user)


@router.get("/attendant/activity", response_model=list[TicketOut])
def attendant_activity(
    ctx: AuthContext = Depends(require_roles(UserRole.ATTENDANT)),
    db: Session = Depends(get_db),
) -> list[TicketOut]:
    return reporting_service.list_attendant_activity(db, ctx.user)


@router.get("/notifications", response_model=NotificationsListResponse)
def get_notifications(
    ctx: AuthContext = Depends(require_roles(UserRole.DRIVER)),
    db: Session = Depends(get_db),
) -> NotificationsListResponse:
    return reporting_service.list_driver_notifications(db, ctx.user)


@router.post("/notifications/{notice_id}/read", response_model=NotificationOut)
def read_notification(
    notice_id: int,
    ctx: AuthContext = Depends(require_roles(UserRole.DRIVER)),
    db: Session = Depends(get_db),
) -> NotificationOut:
    return reporting_service.mark_notification_read(db, ctx.user, notice_id)


@router.post("/notifications/read-all", response_model=MessageResponse)
def read_all_notifications(
    ctx: AuthContext = Depends(require_roles(UserRole.DRIVER)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    count = reporting_service.mark_all_notifications_read(db, ctx.user)
    return MessageResponse(message=f"Marked {count} notification(s) as read.")


@router.get("/admin/settings", response_model=SettingsOut)
def get_settings(
    ctx: AuthContext = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> SettingsOut:
    return reporting_service.get_admin_settings(db)


@router.patch("/admin/settings/hold-minutes", response_model=SettingsOut)
def set_hold_minutes(
    payload: HoldMinutesUpdateRequest,
    ctx: AuthContext = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> SettingsOut:
    return reporting_service.update_hold_minutes(
        db, ctx.user, payload.reservation_hold_minutes
    )


@router.get("/admin/dashboard", response_model=AdminDashboardResponse)
def admin_dashboard(
    date: str | None = Query(default=None),
    ctx: AuthContext = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AdminDashboardResponse:
    return reporting_service.get_admin_dashboard(db, ctx.user, selected_date=date)


@router.get(
    "/admin/records",
    response_model=list[TicketOut] | list[ReservationOut] | list[PaymentRecordOut],
)
def admin_records(
    record_type: str = Query(default="sessions"),
    area_id: int | None = Query(default=None),
    status: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    q: str | None = Query(default=None),
    ctx: AuthContext = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    return reporting_service.search_admin_records(
        db,
        record_type=record_type,
        area_id=area_id,
        status_filter=status,
        date_from=date_from,
        date_to=date_to,
        q=q,
    )


@router.get("/admin/reports", response_model=AdminReportResponse)
def admin_reports(
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    area_id: int | None = Query(default=None),
    ctx: AuthContext = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AdminReportResponse:
    return reporting_service.generate_admin_report(
        db, ctx.user, date_from=date_from, date_to=date_to, area_id=area_id
    )


@router.get("/admin/reports/export.csv")
def admin_reports_csv(
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    area_id: int | None = Query(default=None),
    ctx: AuthContext = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> Response:
    report = reporting_service.generate_admin_report(
        db, ctx.user, date_from=date_from, date_to=date_to, area_id=area_id
    )
    csv_body = reporting_service.export_report_csv(report)
    filename = f"vpms-report-{report.date_from}-to-{report.date_to}.csv"
    return Response(
        content=csv_body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
