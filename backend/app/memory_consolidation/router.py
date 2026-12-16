"""FastAPI router for /api/v1/memory/consolidation endpoints."""

from typing import Annotated

import aiosqlite
from fastapi import APIRouter, Depends, Query

from app.core.database import get_db
from app.memory_consolidation.dreamer import get_consolidation_status, run_consolidation
from app.memory_consolidation.schemas import (
    ConsolidationRunResponse,
    ConsolidationStatusResponse,
    MemoryOverviewResponse,
)
from app.memory_consolidation.store import get_memory_overview

router = APIRouter(prefix="/api/v1/memory/consolidation", tags=["memory_consolidation"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.get("/status", response_model=ConsolidationStatusResponse)
async def read_consolidation_status(db: DbConn) -> ConsolidationStatusResponse:
    """Get L4 consolidation enabled state, cooldown, watermark, and pending backlog."""
    return await get_consolidation_status(db)


@router.post("/run", response_model=ConsolidationRunResponse)
async def trigger_consolidation_run(
    db: DbConn,
    force: Annotated[bool, Query(description="Bypass cooldown and disabled guard")] = False,
) -> ConsolidationRunResponse:
    """Manually trigger L4 memory consolidation (supports ?force=true)."""
    return await run_consolidation(db, force=force)


@router.get("/overview", response_model=MemoryOverviewResponse)
async def read_memory_overview(db: DbConn) -> MemoryOverviewResponse:
    """Return latest Layer-3 life brief, Layer-4 people entities, and Layer-5 relationship policies."""
    return await get_memory_overview(db)
