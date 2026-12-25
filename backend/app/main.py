import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError

from app.api.routes import (
    admin_inventory,
    areas,
    auth,
    health,
    operations,
    profile,
    reservations,
    settlement,
    vehicles,
)
from app.config import settings
from app.database import SessionLocal
from app.services.expiry_service import expire_due_reservations


async def _periodic_expiry_worker(stop_event: asyncio.Event) -> None:
    while not stop_event.is_set():
        try:
            with SessionLocal() as db:
                expire_due_reservations(db)
        except SQLAlchemyError:
            pass
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=30.0)
        except asyncio.TimeoutError:
            continue


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Startup recovery: expire any reservations that elapsed while server was stopped
    try:
        with SessionLocal() as db:
            expire_due_reservations(db)
    except SQLAlchemyError:
        pass

    stop_event = asyncio.Event()
    worker_task = asyncio.create_task(_periodic_expiry_worker(stop_event))
    try:
        yield
    finally:
        stop_event.set()
        worker_task.cancel()
        try:
            await worker_task
        except asyncio.CancelledError:
            pass


def create_app() -> FastAPI:
    app = FastAPI(
        title="Vehicle Parking Management System (VPMS) API",
        version="1.0.0",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_origin_regex=r"^https://[a-z0-9-]+\.(trycloudflare\.com|ngrok-free\.app|ngrok-free\.dev)$",
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token", "X-Background-Poll"],
    )

    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(profile.router, prefix="/api")
    app.include_router(vehicles.router, prefix="/api")
    app.include_router(areas.router, prefix="/api")
    app.include_router(admin_inventory.router, prefix="/api")
    app.include_router(reservations.router, prefix="/api")
    app.include_router(operations.router, prefix="/api")
    app.include_router(settlement.router, prefix="/api")
    return app


app = create_app()
