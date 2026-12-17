"""FastAPI router for /api/v1/presence/* host heartbeat, status, config, and break control."""

from typing import Annotated

import aiosqlite
from fastapi import APIRouter, Depends

from app.core.database import get_db
from app.presence.config import update_break_config
from app.presence.engine import presence_engine
from app.presence.schemas import (
    ActiveBreakResponse,
    BreakActionRequest,
    BreakConfig,
    BreakConfigUpdate,
    BreakTriggerRequest,
    PresenceHeartbeatRequest,
    PresenceStatusResponse,
)

router = APIRouter(prefix="/api/v1/presence", tags=["presence"])
DbDep = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.post("/heartbeat")
async def post_presence_heartbeat(req: PresenceHeartbeatRequest) -> dict[str, object]:
    """Accept high-frequency host or browser presence heartbeats purely in memory."""
    presence_engine.record_heartbeat(req)
    return {"ok": True, "source": req.source, "idle_sec": req.idle_sec}


@router.get("/status", response_model=PresenceStatusResponse)
async def get_presence_status(db: DbDep) -> PresenceStatusResponse:
    """Return current host/browser presence state, sedentary timer, and break config."""
    return await presence_engine.get_status(db)


@router.put("/config", response_model=BreakConfig)
async def put_presence_config(patch: BreakConfigUpdate, db: DbDep) -> BreakConfig:
    """Update persisted 20-20-20 wellness break and presence settings."""
    updated = await update_break_config(db, patch)
    presence_engine.apply_config(updated)
    return updated


@router.post("/break/action")
async def post_break_action(req: BreakActionRequest, db: DbDep) -> dict[str, object]:
    """Mark the currently active break as done, snoozed, or skipped."""
    outcome = await presence_engine.handle_break_action(db, req.action, channel=req.channel)
    return {"ok": outcome is not None, "outcome": outcome}


@router.post("/break/trigger", response_model=ActiveBreakResponse)
async def post_break_trigger(req: BreakTriggerRequest, db: DbDep) -> ActiveBreakResponse:
    """Manually trigger a micro or long break immediately for VirtualCubic/HoloCubic preview."""
    return await presence_engine.trigger_break(db, req.break_type)
