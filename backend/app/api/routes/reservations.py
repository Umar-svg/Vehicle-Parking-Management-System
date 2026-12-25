from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, require_roles
from app.database import get_db
from app.models.entities import UserRole
from app.schemas.operations import ReservationCreateRequest, ReservationOut
from app.services import reservation_service

router = APIRouter(prefix="/reservations", tags=["reservations"])


@router.get("", response_model=list[ReservationOut])
def list_my_reservations(
    ctx: AuthContext = Depends(require_roles(UserRole.DRIVER)),
    db: Session = Depends(get_db),
) -> list[ReservationOut]:
    return reservation_service.list_driver_reservations(db, ctx.user)


@router.post("", response_model=ReservationOut, status_code=status.HTTP_201_CREATED)
def create_reservation(
    payload: ReservationCreateRequest,
    ctx: AuthContext = Depends(require_roles(UserRole.DRIVER)),
    db: Session = Depends(get_db),
) -> ReservationOut:
    return reservation_service.create_reservation(
        db,
        ctx.user,
        vehicle_id=payload.vehicle_id,
        slot_id=payload.slot_id,
    )


@router.get("/{reservation_id}", response_model=ReservationOut)
def get_reservation(
    reservation_id: int,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> ReservationOut:
    return reservation_service.get_reservation_by_id(db, ctx.user, reservation_id)


@router.post("/{reservation_id}/cancel", response_model=ReservationOut)
def cancel_reservation(
    reservation_id: int,
    ctx: AuthContext = Depends(require_roles(UserRole.DRIVER)),
    db: Session = Depends(get_db),
) -> ReservationOut:
    return reservation_service.cancel_reservation(db, ctx.user, reservation_id)
