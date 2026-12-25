from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.entities import UserRole, VehicleType
from app.schemas.auth import AssignedAreaBrief
from app.schemas.common import AppEmail, StrictModel


class VehicleCreateRequest(StrictModel):
    plate_display: str = Field(min_length=2, max_length=32)
    vehicle_type: VehicleType


class VehicleUpdateRequest(StrictModel):
    plate_display: str | None = Field(default=None, min_length=2, max_length=32)
    vehicle_type: VehicleType


class VehicleOut(BaseModel):
    vehicle_id: int
    owner_id: int | None
    plate_display: str
    plate_normalized: str
    vehicle_type: VehicleType
    is_active: bool
    has_live_claim: bool = False
    created_at: str


class AreaCreateRequest(StrictModel):
    name: str = Field(min_length=2, max_length=120)
    location: str = Field(min_length=2, max_length=255)
    hourly_rate: Decimal = Field(ge=Decimal("0.00"), max_digits=10, decimal_places=2)


class AreaUpdateRequest(StrictModel):
    name: str = Field(min_length=2, max_length=120)
    location: str = Field(min_length=2, max_length=255)


class StatusToggleRequest(StrictModel):
    is_active: bool


class RateUpdateRequest(StrictModel):
    hourly_rate: Decimal = Field(ge=Decimal("0.00"), max_digits=10, decimal_places=2)


class SlotCreateRequest(StrictModel):
    slot_number: str = Field(min_length=1, max_length=32)
    vehicle_type: VehicleType


class SlotUpdateRequest(StrictModel):
    slot_number: str = Field(min_length=1, max_length=32)
    vehicle_type: VehicleType


class SlotCountsOut(BaseModel):
    total: int
    available: int
    reserved: int
    occupied: int
    inactive: int
    available_car: int
    available_motorcycle: int


class AreaOut(BaseModel):
    area_id: int
    name: str
    location: str
    is_active: bool
    current_hourly_rate: Decimal
    counts: SlotCountsOut
    created_at: str


class SlotOut(BaseModel):
    slot_id: int
    area_id: int
    slot_number: str
    vehicle_type: VehicleType
    is_active: bool
    status: str  # available | reserved | occupied | inactive
    claim_type: str | None = None
    reservation_id: int | None = None
    session_id: int | None = None
    claimed_plate: str | None = None


class AreaSlotsResponse(BaseModel):
    area: AreaOut
    slots: list[SlotOut]
    server_time_utc: str


class CreateAttendantRequest(StrictModel):
    name: str = Field(min_length=2, max_length=120)
    email: AppEmail
    phone: str | None = Field(default=None, max_length=32)
    password: str = Field(min_length=8, max_length=128)
    area_ids: list[int] = Field(min_length=1)


class UpdateAttendantAreasRequest(StrictModel):
    area_ids: list[int]


class AdminUserOut(BaseModel):
    user_id: int
    name: str
    email: str
    phone: str | None
    role: UserRole
    is_active: bool
    created_at: str
    assigned_areas: list[AssignedAreaBrief] = Field(default_factory=list)
    vehicle_count: int = 0
    has_live_claim: bool = False
