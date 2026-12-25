"""FastAPI router for /api/v1/decision/* (gate toggles, traces, and .iki avatar capabilities)."""

from typing import Annotated

import aiosqlite
from fastapi import APIRouter, Depends

from app.core.database import get_db
from app.decision.avatar_capabilities import (
    get_avatar_capabilities,
    save_avatar_capabilities,
)
from app.decision.avatar_schemas import AvatarCapabilitiesPayload
from app.decision.schemas import (
    DecisionConfigResponse,
    DecisionConfigUpdate,
    DecisionTraceItem,
)
from app.decision.service import (
    get_decision_config,
    get_recent_traces,
    update_decision_config,
)

router = APIRouter(prefix="/api/v1/decision", tags=["decision"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.get("/config", response_model=DecisionConfigResponse)
async def read_decision_config(db: DbConn) -> DecisionConfigResponse:
    """Return Decision role status and per-gate toggle configuration."""
    return await get_decision_config(db)


@router.put("/config", response_model=DecisionConfigResponse)
async def save_decision_config(
    payload: DecisionConfigUpdate,
    db: DbConn,
) -> DecisionConfigResponse:
    """Update individual M14B/M15C Decision gate toggle switches."""
    return await update_decision_config(db, payload)


@router.get("/recent", response_model=list[DecisionTraceItem])
async def read_recent_decision_traces() -> list[DecisionTraceItem]:
    """Return up to 20 most recent sanitized Decision diagnostic traces."""
    return get_recent_traces()


@router.get("/avatar-capabilities", response_model=AvatarCapabilitiesPayload)
async def read_avatar_capabilities(db: DbConn) -> AvatarCapabilitiesPayload:
    """Return the currently registered .iki avatar capabilities for Gate 4."""
    return await get_avatar_capabilities(db)


@router.put("/avatar-capabilities", response_model=AvatarCapabilitiesPayload)
async def sync_avatar_capabilities(
    payload: AvatarCapabilitiesPayload,
    db: DbConn,
) -> AvatarCapabilitiesPayload:
    """Register or update the active .iki avatar capabilities from frontend."""
    return await save_avatar_capabilities(db, payload)
