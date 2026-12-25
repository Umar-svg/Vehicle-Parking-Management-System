from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.entities import ReservationStatus, SessionStatus, VehicleType
from app.schemas.common import StrictModel
from app.schemas.inventory import SlotOut, VehicleOut


class ReservationCreateRequest(StrictModel):
    vehicle_id: int
    slot_id: int


class ReservationOut(BaseModel):
    reservation_id: int
    reference: str
    user_id: int
    vehicle_id: int
    slot_id: int
    area_id: int
    area_name: str
    area_location: str
    slot_number: str
    vehicle_plate: str
    vehicle_type: VehicleType
    confirmed_at: str
    expires_at: str
    closed_at: str | None = None
    status: ReservationStatus
    remaining_seconds: int = 0
    server_time_utc: str


class AttendantVehicleLookupResponse(BaseModel):
    found: bool
    normalized_plate: str
    vehicle: VehicleOut | None = None
    matching_reservation: ReservationOut | None = None
    other_area_reservation: ReservationOut | None = None
    active_session_id: int | None = None
    active_ticket_reference: str | None = None
    can_register_walkin: bool = False
    can_check_in: bool = False
    conflict_reason: str | None = None
    compatible_available_slots: list[SlotOut] = Field(default_factory=list)
    server_time_utc: str


class EntryCreateRequest(StrictModel):
    area_id: int
    vehicle_id: int
    slot_id: int | None = None


class TicketOut(BaseModel):
    ticket_id: int
    session_id: int
    reference: str
    issued_at: str
    area_id: int
    area_name: str
    area_location: str
    slot_number: str
    vehicle_plate: str
    vehicle_type: VehicleType
    hourly_rate_snapshot: Decimal
    entry_time: str
    checkout_time: str | None = None
    duration_seconds: int | None = None
    billed_hours: int | None = None
    fee_amount: Decimal | None = None
    status: SessionStatus
    reservation_reference: str | None = None
    payment_method: str | None = None
    payment_amount: Decimal | None = None
    payment_local_reference: str | None = None
    paid_at: str | None = None
