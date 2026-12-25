from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.clock import to_utc_iso, utcnow
from app.config import settings
from app.database import check_database_health, get_db
from app.schemas.common import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    try:
        check_database_health(db)
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connectivity check failed.",
        )
    return HealthResponse(
        status="ok",
        database="connected",
        server_time_utc=to_utc_iso(utcnow()) or "",
        display_timezone=settings.display_timezone,
    )
