"""FastAPI router for /api/v1/proactive endpoints."""

from typing import Annotated, Any

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.core.database import get_db
from app.proactive.interest_share import run_opportunistic_interest_share
from app.proactive.scheduler import sync_proactive_jobs
from app.proactive.schemas import (
    ProactiveConfigResponse,
    ProactiveConfigUpdate,
    ProactiveRuleCreate,
    ProactiveRuleResponse,
    ProactiveRuleUpdate,
    ProactiveTriggerResponse,
)
from app.proactive.service import (
    create_proactive_rule,
    delete_proactive_rule,
    get_proactive_config,
    list_proactive_rules,
    trigger_proactive_rule,
    update_proactive_config,
    update_proactive_rule,
)

router = APIRouter(prefix="/api/v1/proactive", tags=["proactive"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.get("/config", response_model=ProactiveConfigResponse)
async def read_proactive_config(db: DbConn) -> ProactiveConfigResponse:
    """Get global proactive companion settings (quiet hours, worker LLM, toggles)."""
    return await get_proactive_config(db)


@router.put("/config", response_model=ProactiveConfigResponse)
async def save_proactive_config(
    payload: ProactiveConfigUpdate,
    db: DbConn,
) -> ProactiveConfigResponse:
    """Update global proactive settings and resync APScheduler jobs."""
    cfg = await update_proactive_config(db, payload)
    await sync_proactive_jobs(db)
    return cfg


@router.get("/rules", response_model=list[ProactiveRuleResponse])
async def read_proactive_rules(db: DbConn) -> list[ProactiveRuleResponse]:
    """List all proactive companion and review rules."""
    return await list_proactive_rules(db)


@router.post(
    "/rules",
    response_model=ProactiveRuleResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_proactive_rule(
    payload: ProactiveRuleCreate,
    db: DbConn,
) -> ProactiveRuleResponse:
    """Create a proactive companion rule and sync scheduler jobs."""
    created = await create_proactive_rule(db, payload)
    await sync_proactive_jobs(db)
    return created


@router.patch("/rules/{rule_id}", response_model=ProactiveRuleResponse)
async def patch_proactive_rule(
    rule_id: int,
    patch: ProactiveRuleUpdate,
    db: DbConn,
) -> ProactiveRuleResponse:
    """Update a proactive companion rule and sync scheduler jobs."""
    updated = await update_proactive_rule(db, rule_id, patch)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rule not found")
    await sync_proactive_jobs(db)
    return updated


@router.delete("/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_proactive_rule(rule_id: int, db: DbConn) -> Response:
    """Delete a proactive rule and remove its scheduled job."""
    deleted = await delete_proactive_rule(db, rule_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rule not found")
    await sync_proactive_jobs(db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/rules/{rule_id}/trigger", response_model=ProactiveTriggerResponse)
async def trigger_rule_now(
    rule_id: int,
    db: DbConn,
    force: bool = True,
) -> ProactiveTriggerResponse:
    """Manually trigger/test-run a proactive rule."""
    res = await trigger_proactive_rule(db, rule_id, force=force)
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rule not found")
    return res


@router.post("/interest-share/run")
async def run_interest_share_now(
    db: DbConn,
    force: bool = True,
    seed_id: int | None = None,
) -> dict[str, Any]:
    """Manually trigger an opportunistic interest exploration & share run."""
    return await run_opportunistic_interest_share(db, force=force, seed_id=seed_id)
