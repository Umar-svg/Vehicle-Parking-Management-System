from pydantic import BaseModel, Field

from app.models.entities import UserRole
from app.schemas.common import AppEmail, StrictModel


class RegisterDriverRequest(StrictModel):
    name: str = Field(min_length=2, max_length=120)
    email: AppEmail
    phone: str | None = Field(default=None, max_length=32)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(StrictModel):
    email: AppEmail
    password: str = Field(min_length=1, max_length=128)


class UpdateProfileRequest(StrictModel):
    name: str = Field(min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=32)


class ChangePasswordRequest(StrictModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class AssignedAreaBrief(BaseModel):
    area_id: int
    name: str
    location: str
    is_active: bool


class UserOut(BaseModel):
    user_id: int
    name: str
    email: str
    phone: str | None
    role: UserRole
    is_active: bool
    created_at: str
    assigned_areas: list[AssignedAreaBrief] = Field(default_factory=list)


class AuthSessionResponse(BaseModel):
    user: UserOut
    csrf_token: str
    server_time_utc: str
    idle_timeout_minutes: int
