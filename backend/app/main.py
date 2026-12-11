"""FastAPI application factory, lifespan management, and root routers (< 80 lines)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.agent.persona import ensure_default_persona
from app.agent.router import router as agent_router
from app.core.config import get_settings
from app.core.database import get_db_connection, init_db
from app.core.schemas import HealthResponse
from app.cubic_gateway.hub import cubic_hub
from app.cubic_gateway.router import router as cubic_router
from app.finance.router import router as finance_router
from app.scheduler.engine import scheduler_engine
from app.scheduler.router import router as scheduler_router
from app.settings.providers import ensure_default_provider
from app.settings.router import router as settings_router


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize SQLite WAL DB, defaults, Cubic EventBus + IDLE sync, and APScheduler."""
    await init_db()
    async with get_db_connection() as db:
        await ensure_default_persona(db)
        await ensure_default_provider(db)
    cubic_hub.bind_event_bus()
    cubic_hub.start_idle_sync()
    scheduler_engine.start()
    try:
        yield
    finally:
        cubic_hub.stop_idle_sync()
        scheduler_engine.stop()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    for rtr in (settings_router, finance_router, scheduler_router, cubic_router, agent_router):
        application.include_router(rtr)

    @application.get("/api/v1/health", response_model=HealthResponse, tags=["health"])
    async def health_check() -> HealthResponse:
        """Return service health, Firefly configuration state, and connected terminals count."""
        cfg = get_settings()
        return HealthResponse(
            status="ok",
            service=cfg.app_name,
            version=cfg.app_version,
            environment=cfg.wasat_env,
            firefly_configured=bool(cfg.firefly_api_token.strip()),
            connected_terminals=cubic_hub.connected_count,
        )

    return application


app = create_app()
