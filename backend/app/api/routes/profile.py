from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, require_roles
from app.database import get_db
from app.models.entities import UserRole
from app.schemas.auth import ChangePasswordRequest, UpdateProfileRequest, UserOut
from app.schemas.common import MessageResponse
from app.services import auth_service

router = APIRouter(prefix="/profile", tags=["profile"])


@router.patch("", response_model=UserOut)
def update_profile(
    payload: UpdateProfileRequest,
    ctx: AuthContext = Depends(require_roles(UserRole.DRIVER)),
    db: Session = Depends(get_db),
) -> UserOut:
    updated = auth_service.update_driver_profile(
        db, ctx.user, name=payload.name, phone=payload.phone
    )
    return auth_service.serialize_user(db, updated)


@router.post("/change-password", response_model=MessageResponse)
def change_password(
    payload: ChangePasswordRequest,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    auth_service.change_own_password(
        db,
        ctx.user,
        ctx.session,
        current_password=payload.current_password,
        new_password=payload.new_password,
    )
    return MessageResponse(message="Password updated successfully.")
