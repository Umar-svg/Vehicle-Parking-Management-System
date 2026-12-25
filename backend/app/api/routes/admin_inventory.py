from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_roles
from app.database import get_db
from app.models.entities import UserRole
from app.schemas.inventory import (
    AdminUserOut,
    AreaCreateRequest,
    AreaOut,
    AreaUpdateRequest,
    CreateAttendantRequest,
    RateUpdateRequest,
    SlotCreateRequest,
    SlotOut,
    SlotUpdateRequest,
    StatusToggleRequest,
    UpdateAttendantAreasRequest,
)
from app.services import inventory_service

router = APIRouter(prefix="/admin", tags=["admin-inventory"])


@router.post("/areas", response_model=AreaOut, status_code=status.HTTP_201_CREATED)
def create_area(
    payload: AreaCreateRequest,
    ctx: AuthContext = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AreaOut:
    return inventory_service.create_area(
        db,
        ctx.user,
        name=payload.name,
        location=payload.location,
        hourly_rate=payload.hourly_rate,
    )


@router.patch("/areas/{area_id}", response_model=AreaOut)
def update_area(
    area_id: int,
    payload: AreaUpdateRequest,
    ctx: AuthContext = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AreaOut:
    return inventory_service.update_area(
        db, area_id, name=payload.name, location=payload.location
    )


@router.post("/areas/{area_id}/status", response_model=AreaOut)
def toggle_area_status(
    area_id: int,
    payload: StatusToggleRequest,
    ctx: AuthContext = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AreaOut:
    return inventory_service.set_area_status(db, area_id, is_active=payload.is_active)


@router.post("/areas/{area_id}/rate", response_model=AreaOut)
def update_area_rate(
    area_id: int,
    payload: RateUpdateRequest,
    ctx: AuthContext = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AreaOut:
    return inventory_service.set_area_rate(
        db, ctx.user, area_id, hourly_rate=payload.hourly_rate
    )


@router.post("/areas/{area_id}/slots", response_model=SlotOut, status_code=status.HTTP_201_CREATED)
def create_slot(
    area_id: int,
    payload: SlotCreateRequest,
    ctx: AuthContext = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> SlotOut:
    return inventory_service.create_slot(
        db, area_id, slot_number=payload.slot_number, vehicle_type=payload.vehicle_type
    )


@router.patch("/slots/{slot_id}", response_model=SlotOut)
def update_slot(
    slot_id: int,
    payload: SlotUpdateRequest,
    ctx: AuthContext = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> SlotOut:
    return inventory_service.update_slot(
        db, slot_id, slot_number=payload.slot_number, vehicle_type=payload.vehicle_type
    )


@router.post("/slots/{slot_id}/status", response_model=SlotOut)
def toggle_slot_status(
    slot_id: int,
    payload: StatusToggleRequest,
    ctx: AuthContext = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> SlotOut:
    return inventory_service.set_slot_status(db, slot_id, is_active=payload.is_active)


@router.get("/users", response_model=list[AdminUserOut])
def list_users(
    role: UserRole | None = Query(default=None),
    q: str | None = Query(default=None),
    ctx: AuthContext = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[AdminUserOut]:
    return inventory_service.list_admin_users(db, role=role, q=q)


@router.post("/attendants", response_model=AdminUserOut, status_code=status.HTTP_201_CREATED)
def create_attendant(
    payload: CreateAttendantRequest,
    ctx: AuthContext = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AdminUserOut:
    return inventory_service.create_attendant(
        db,
        name=payload.name,
        email=payload.email,
        phone=payload.phone,
        password=payload.password,
        area_ids=payload.area_ids,
    )


@router.put("/attendants/{user_id}/areas", response_model=AdminUserOut)
def update_attendant_areas(
    user_id: int,
    payload: UpdateAttendantAreasRequest,
    ctx: AuthContext = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AdminUserOut:
    return inventory_service.update_attendant_areas(db, user_id, area_ids=payload.area_ids)


@router.post("/users/{user_id}/status", response_model=AdminUserOut)
def toggle_user_status(
    user_id: int,
    payload: StatusToggleRequest,
    ctx: AuthContext = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AdminUserOut:
    return inventory_service.set_user_status(db, ctx.user, user_id, is_active=payload.is_active)
