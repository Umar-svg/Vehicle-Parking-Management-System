from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context
from app.database import get_db
from app.models.entities import VehicleType
from app.schemas.inventory import AreaOut, AreaSlotsResponse
from app.services import inventory_service

router = APIRouter(prefix="/areas", tags=["areas"])


@router.get("", response_model=list[AreaOut])
def list_areas(
    q: str | None = Query(default=None),
    vehicle_type: VehicleType | None = Query(default=None),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> list[AreaOut]:
    return inventory_service.list_areas_for_user(db, ctx.user, q=q, vehicle_type=vehicle_type)


@router.get("/{area_id}/slots", response_model=AreaSlotsResponse)
def get_area_slots(
    area_id: int,
    vehicle_type: VehicleType | None = Query(default=None),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> AreaSlotsResponse:
    return inventory_service.get_area_slots_for_user(
        db, ctx.user, area_id, vehicle_type=vehicle_type
    )
