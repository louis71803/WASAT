"""FastAPI application factory and health endpoint (< 40 lines)."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api_router import register_routers
from app.core.config import get_settings
from app.core.lifespan import lifespan
from app.core.schemas import HealthResponse
from app.cubic_gateway.hub import cubic_hub


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()
    application = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_routers(application)

    @application.get("/api/v1/health", response_model=HealthResponse, tags=["health"])
    async def health_check() -> HealthResponse:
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
