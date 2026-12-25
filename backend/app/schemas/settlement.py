from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.entities import (
    NotificationType,
    PaymentMethod,
    ReservationStatus,
    SessionStatus,
    VehicleType,
)
from app.schemas.auth import UserOut
from app.schemas.common import StrictModel
from app.schemas.inventory import AreaOut, SlotCountsOut
from app.schemas.operations import TicketOut


class PaymentCreateRequest(StrictModel):
    method: PaymentMethod
    amount: Decimal = Field(ge=Decimal("0.00"), max_digits=10, decimal_places=2)
    local_reference: str | None = Field(default=None, max_length=64)


class ReceiptOut(BaseModel):
    payment_id: int
    session_id: int
    ticket_reference: str
    area_name: str
    area_location: str
    slot_number: str
    vehicle_plate: str
    vehicle_type: VehicleType
    hourly_rate_snapshot: Decimal
    entry_time: str
    checkout_time: str
    duration_seconds: int
    billed_hours: int
    fee_amount: Decimal
    amount_paid: Decimal
    payment_method: PaymentMethod
    payment_method_label: str
    local_reference: str | None = None
    paid_at: str
    recorded_by_name: str


class NotificationOut(BaseModel):
    notice_id: int
    event_type: NotificationType
    message: str
    is_read: bool
    created_at: str
    read_at: str | None = None


class NotificationsListResponse(BaseModel):
    unread_count: int
    items: list[NotificationOut]


class HoldMinutesUpdateRequest(StrictModel):
    reservation_hold_minutes: int = Field(ge=5, le=60)


class SettingsOut(BaseModel):
    reservation_hold_minutes: int
    display_timezone: str
    session_idle_timeout_minutes: int


class AdminDashboardResponse(BaseModel):
    selected_date: str
    display_timezone: str
    slot_totals: SlotCountsOut
    live_sessions_count: int
    awaiting_payment_count: int
    paid_revenue_for_date: Decimal
    paid_transactions_for_date: int
    areas: list[AreaOut]
    server_time_utc: str


class PaymentRecordOut(BaseModel):
    payment_id: int
    session_id: int
    ticket_reference: str
    area_id: int
    area_name: str
    slot_number: str
    vehicle_plate: str
    amount: Decimal
    method: PaymentMethod
    method_label: str
    local_reference: str | None
    paid_at: str
    recorded_by_name: str


class AreaReportRow(BaseModel):
    area_id: int
    area_name: str
    is_active: bool
    entries_count: int
    completions_count: int
    paid_revenue: Decimal
    current_available: int
    current_reserved: int
    current_occupied: int
    current_inactive: int


class AdminReportResponse(BaseModel):
    date_from: str
    date_to: str
    display_timezone: str
    area_id: int | None
    entries_count: int
    completions_count: int
    paid_transactions_count: int
    paid_revenue_total: Decimal
    cash_revenue: Decimal
    simulated_digital_revenue: Decimal
    zero_fee_count: int
    current_live_occupancy: SlotCountsOut
    occupancy_percent: float
    by_area: list[AreaReportRow]
    generated_at_utc: str


class AttendantDashboardSummary(BaseModel):
    assigned_area_count: int
    available_slots_total: int
    reserved_slots_total: int
    occupied_slots_total: int
    active_sessions_count: int
    awaiting_payment_count: int
    my_activity_count: int
    my_completed_count: int


class AttendantDashboardResponse(BaseModel):
    attendant: UserOut
    summary: AttendantDashboardSummary
    assigned_areas: list[AreaOut]
    active_sessions: list[TicketOut]
    awaiting_payment_sessions: list[TicketOut]
    recent_activity: list[TicketOut]
    server_time_utc: str
