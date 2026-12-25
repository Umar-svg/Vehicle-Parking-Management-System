from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, require_roles
from app.database import get_db
from app.models.entities import UserRole
from app.schemas.inventory import VehicleCreateRequest, VehicleOut
from app.schemas.operations import (
    AttendantVehicleLookupResponse,
    EntryCreateRequest,
    TicketOut,
)
from app.services import entry_service, inventory_service

router = APIRouter(tags=["entry-and-tickets"])


@router.get("/attendant/vehicles/lookup", response_model=AttendantVehicleLookupResponse)
def attendant_lookup_vehicle(
    plate: str = Query(min_length=1),
    area_id: int = Query(...),
    ctx: AuthContext = Depends(require_roles(UserRole.ATTENDANT)),
    db: Session = Depends(get_db),
) -> AttendantVehicleLookupResponse:
    return entry_service.lookup_vehicle_for_entry(db, ctx.user, raw_plate=plate, area_id=area_id)


@router.post(
    "/attendant/vehicles/walk-in",
    response_model=VehicleOut,
    status_code=status.HTTP_201_CREATED,
)
def attendant_register_walkin(
    payload: VehicleCreateRequest,
    ctx: AuthContext = Depends(require_roles(UserRole.ATTENDANT)),
    db: Session = Depends(get_db),
) -> VehicleOut:
    return inventory_service.register_vehicle(
        db,
        owner_id=None,
        plate_display=payload.plate_display,
        vehicle_type=payload.vehicle_type,
    )


@router.post("/attendant/entries", response_model=TicketOut, status_code=status.HTTP_201_CREATED)
def attendant_create_entry(
    payload: EntryCreateRequest,
    ctx: AuthContext = Depends(require_roles(UserRole.ATTENDANT)),
    db: Session = Depends(get_db),
) -> TicketOut:
    return entry_service.create_entry(
        db,
        ctx.user,
        area_id=payload.area_id,
        vehicle_id=payload.vehicle_id,
        slot_id=payload.slot_id,
    )


@router.get("/attendant/sessions", response_model=list[TicketOut])
def attendant_live_sessions(
    area_id: int | None = Query(default=None),
    q: str | None = Query(default=None),
    ctx: AuthContext = Depends(require_roles(UserRole.ATTENDANT)),
    db: Session = Depends(get_db),
) -> list[TicketOut]:
    return entry_service.lookup_sessions_for_user(
        db, ctx.user, q=q, live_only=True, area_id=area_id
    )


@router.get("/sessions/lookup", response_model=list[TicketOut])
def lookup_sessions(
    q: str | None = Query(default=None),
    live_only: bool = Query(default=True),
    area_id: int | None = Query(default=None),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> list[TicketOut]:
    return entry_service.lookup_sessions_for_user(
        db, ctx.user, q=q, live_only=live_only, area_id=area_id
    )


@router.get("/sessions/{session_id}", response_model=TicketOut)
def get_session(
    session_id: int,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> TicketOut:
    return entry_service.get_session_for_user(db, ctx.user, session_id)


@router.get("/tickets/{reference}", response_model=TicketOut)
def get_ticket_by_ref(
    reference: str,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> TicketOut:
    return entry_service.get_ticket_by_reference(db, ctx.user, reference)
