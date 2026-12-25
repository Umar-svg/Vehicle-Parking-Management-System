from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, resolve_session_cookie_name
from app.clock import to_utc_iso, utcnow
from app.config import settings
from app.database import get_db
from app.schemas.auth import AuthSessionResponse, LoginRequest, RegisterDriverRequest, UserOut
from app.schemas.common import MessageResponse
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _is_https_request(request: Request) -> bool:
    if settings.cookie_secure:
        return True
    if request.url.scheme == "https":
        return True
    forwarded_proto = request.headers.get("x-forwarded-proto", "")
    first_proto = forwarded_proto.split(",")[0].strip().lower()
    return first_proto == "https"


def _set_session_cookie(request: Request, response: Response, raw_token: str) -> None:
    response.set_cookie(
        key=resolve_session_cookie_name(request),
        value=raw_token,
        httponly=True,
        samesite=settings.cookie_samesite,
        secure=_is_https_request(request),
        path="/",
    )


def _clear_session_cookie(request: Request, response: Response) -> None:
    response.delete_cookie(
        key=resolve_session_cookie_name(request),
        path="/",
        httponly=True,
        samesite=settings.cookie_samesite,
        secure=_is_https_request(request),
    )


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register_driver(
    payload: RegisterDriverRequest,
    db: Session = Depends(get_db),
) -> UserOut:
    user = auth_service.register_driver(
        db,
        name=payload.name,
        email=str(payload.email),
        phone=payload.phone,
        password=payload.password,
    )
    return auth_service.serialize_user(db, user)


@router.post("/login", response_model=AuthSessionResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    user, raw_token, session_row = auth_service.authenticate_user(
        db,
        email=str(payload.email),
        password=payload.password,
    )
    _set_session_cookie(request, response, raw_token)
    return AuthSessionResponse(
        user=auth_service.serialize_user(db, user),
        csrf_token=session_row.csrf_token,
        server_time_utc=to_utc_iso(utcnow()) or "",
        idle_timeout_minutes=settings.session_idle_timeout_minutes,
    )


@router.post("/logout", response_model=MessageResponse)
def logout(
    request: Request,
    response: Response,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    auth_service.revoke_session(db, ctx.session)
    _clear_session_cookie(request, response)
    return MessageResponse(message="Logged out successfully.")


@router.get("/me", response_model=AuthSessionResponse)
def me(
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    return AuthSessionResponse(
        user=auth_service.serialize_user(db, ctx.user),
        csrf_token=ctx.session.csrf_token,
        server_time_utc=to_utc_iso(utcnow()) or "",
        idle_timeout_minutes=settings.session_idle_timeout_minutes,
    )
