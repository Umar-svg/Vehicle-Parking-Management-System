from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_roles
from app.database import get_db
from app.models.entities import UserRole
from app.schemas.inventory import VehicleCreateRequest, VehicleOut, VehicleUpdateRequest
from app.services import inventory_service

router = APIRouter(prefix="/vehicles", tags=["vehicles"])


@router.get("", response_model=list[VehicleOut])
def list_my_vehicles(
    ctx: AuthContext = Depends(require_roles(UserRole.DRIVER)),
    db: Session = Depends(get_db),
) -> list[VehicleOut]:
    return inventory_service.list_driver_vehicles(db, ctx.user)


@router.post("", response_model=VehicleOut, status_code=status.HTTP_201_CREATED)
def register_my_vehicle(
    payload: VehicleCreateRequest,
    ctx: AuthContext = Depends(require_roles(UserRole.DRIVER)),
    db: Session = Depends(get_db),
) -> VehicleOut:
    return inventory_service.register_vehicle(
        db,
        owner_id=ctx.user.user_id,
        plate_display=payload.plate_display,
        vehicle_type=payload.vehicle_type,
    )


@router.patch("/{vehicle_id}", response_model=VehicleOut)
def update_my_vehicle(
    vehicle_id: int,
    payload: VehicleUpdateRequest,
    ctx: AuthContext = Depends(require_roles(UserRole.DRIVER)),
    db: Session = Depends(get_db),
) -> VehicleOut:
    return inventory_service.update_driver_vehicle(
        db,
        ctx.user,
        vehicle_id,
        plate_display=payload.plate_display,
        vehicle_type=payload.vehicle_type,
    )


@router.post("/{vehicle_id}/deactivate", response_model=VehicleOut)
def deactivate_my_vehicle(
    vehicle_id: int,
    ctx: AuthContext = Depends(require_roles(UserRole.DRIVER)),
    db: Session = Depends(get_db),
) -> VehicleOut:
    return inventory_service.set_driver_vehicle_status(db, ctx.user, vehicle_id, is_active=False)


@router.post("/{vehicle_id}/reactivate", response_model=VehicleOut)
def reactivate_my_vehicle(
    vehicle_id: int,
    ctx: AuthContext = Depends(require_roles(UserRole.DRIVER)),
    db: Session = Depends(get_db),
) -> VehicleOut:
    return inventory_service.set_driver_vehicle_status(db, ctx.user, vehicle_id, is_active=True)
