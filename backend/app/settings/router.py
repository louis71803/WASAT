"""FastAPI router for /api/v1/settings endpoints."""

from typing import Annotated

import aiosqlite
from fastapi import APIRouter, Depends

from app.core.database import get_db
from app.settings.schemas import (
    AppSettingsResponse,
    AppSettingsUpdate,
    ConnectionTestResponse,
)
from app.settings.service import (
    get_masked_settings,
    test_firefly_connection,
    test_llm_connection,
    update_settings,
)

router = APIRouter(prefix="/api/v1/settings", tags=["settings"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.get("", response_model=AppSettingsResponse)
async def read_settings(db: DbConn) -> AppSettingsResponse:
    """Get current application settings with secret keys masked."""
    return await get_masked_settings(db)


@router.put("", response_model=AppSettingsResponse)
async def save_settings(payload: AppSettingsUpdate, db: DbConn) -> AppSettingsResponse:
    """Update application settings, encrypting secret keys in SQLite."""
    return await update_settings(db, payload)


@router.post("/test-firefly", response_model=ConnectionTestResponse)
async def check_firefly(db: DbConn) -> ConnectionTestResponse:
    """Test connectivity to the configured Firefly III instance."""
    return await test_firefly_connection(db)


@router.post("/test-llm", response_model=ConnectionTestResponse)
async def check_llm(db: DbConn) -> ConnectionTestResponse:
    """Test connectivity to the configured LLM provider."""
    return await test_llm_connection(db)
