"""FastAPI application factory and health endpoint (< 60 lines)."""

import sqlite3
from contextlib import suppress
from urllib.parse import urlparse

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api_router import register_routers
from app.core.config import get_settings
from app.core.database import get_db_connection
from app.core.lifespan import lifespan
from app.core.schemas import HealthResponse
from app.cubic_gateway.hub import cubic_hub


def _extract_host_port(raw_url: str) -> str:
    parsed = urlparse(raw_url.strip())
    if parsed.netloc:
        return parsed.netloc
    return raw_url.strip().replace("http://", "").replace("https://", "").split("/")[0]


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
        ff_url = cfg.firefly_base_url
        ff_token_set = bool(cfg.firefly_api_token.strip())
        with suppress(sqlite3.Error, OSError):
            async with get_db_connection() as db:
                cur = await db.execute(
                    "SELECT key, value FROM app_settings WHERE key IN ('firefly_base_url', 'firefly_api_token')"
                )
                for row in await cur.fetchall():
                    if row["key"] == "firefly_base_url" and str(row["value"]).strip():
                        ff_url = str(row["value"])
                    elif row["key"] == "firefly_api_token" and str(row["value"]).strip():
                        ff_token_set = True
        return HealthResponse(
            status="ok",
            service=cfg.app_name,
            version=cfg.app_version,
            env=cfg.wasat_env,
            environment=cfg.wasat_env,
            firefly_target=_extract_host_port(ff_url),
            firefly_configured=ff_token_set,
            connected_terminals=cubic_hub.connected_count,
        )

    return application


app = create_app()
