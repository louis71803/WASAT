"""FastAPI router for /api/v1/memory/consolidation endpoints (dreaming, CRUD, export, safe forget)."""

from typing import Annotated

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.agent.forget_service import execute_forget_plan, plan_forget_memory
from app.agent.tombstones import list_tombstones
from app.core.database import get_db
from app.memory_consolidation.cleanup import run_safe_memory_cleanup
from app.memory_consolidation.crud import (
    create_person,
    create_policy,
    delete_person,
    delete_policy,
    list_people,
    list_policies,
    update_person,
    update_policy,
)
from app.memory_consolidation.dreamer import get_consolidation_status, run_consolidation
from app.memory_consolidation.exporter import export_memory_markdown
from app.memory_consolidation.schemas import (
    ConsolidationCleanupRequest,
    ConsolidationCleanupResponse,
    ConsolidationConfigUpdate,
    ConsolidationRunResponse,
    ConsolidationStatusResponse,
    ForgetExecuteRequest,
    ForgetExecuteResponse,
    ForgetPlanRequest,
    ForgetPlanResponse,
    MemoryExportResponse,
    MemoryOverviewResponse,
    PersonCreateRequest,
    PersonEntityItem,
    PersonUpdateRequest,
    PolicyCreateRequest,
    PolicyUpdateRequest,
    RelationshipPolicyItem,
    TombstoneItem,
    TombstonesListResponse,
)
from app.memory_consolidation.store import (
    get_memory_overview,
    update_consolidation_config,
)

router = APIRouter(prefix="/api/v1/memory/consolidation", tags=["memory_consolidation"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.get("/status", response_model=ConsolidationStatusResponse)
async def read_consolidation_status(db: DbConn) -> ConsolidationStatusResponse:
    """Get L4 consolidation enabled state, cooldown, watermark, and pending backlog."""
    return await get_consolidation_status(db)


@router.put("/config", response_model=ConsolidationStatusResponse)
async def save_consolidation_config(
    payload: ConsolidationConfigUpdate,
    db: DbConn,
) -> ConsolidationStatusResponse:
    """Toggle L4 consolidation or optional daily auto-digest generation."""
    await update_consolidation_config(
        db,
        enabled=payload.enabled,
        auto_digest_enabled=payload.auto_digest_enabled,
    )
    return await get_consolidation_status(db)


@router.post("/cleanup", response_model=ConsolidationCleanupResponse)
async def cleanup_redundant_memory(
    payload: ConsolidationCleanupRequest,
    db: DbConn,
) -> ConsolidationCleanupResponse:
    """One-click safe cleanup of paused/duplicate auto_inferred memory (zero impact on user_explicit)."""
    return await run_safe_memory_cleanup(db, payload)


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


@router.get("/people", response_model=list[PersonEntityItem])
async def api_list_people(db: DbConn) -> list[PersonEntityItem]:
    """List all Layer-4 people profiles."""
    return await list_people(db)


@router.post("/people", response_model=PersonEntityItem, status_code=status.HTTP_201_CREATED)
async def api_create_person(payload: PersonCreateRequest, db: DbConn) -> PersonEntityItem:
    """Create a manual Layer-4 person profile (marked user_explicit)."""
    try:
        return await create_person(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.patch("/people/{person_id}", response_model=PersonEntityItem)
async def api_update_person(
    person_id: int, payload: PersonUpdateRequest, db: DbConn
) -> PersonEntityItem:
    """Update a Layer-4 person profile (marked user_explicit)."""
    try:
        updated = await update_person(db, person_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found.")
    return updated


@router.delete("/people/{person_id}")
async def api_delete_person(person_id: int, db: DbConn) -> dict[str, bool]:
    """Delete a Layer-4 person profile by ID."""
    deleted = await delete_person(db, person_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Person not found.")
    return {"deleted": True}


@router.get("/policies", response_model=list[RelationshipPolicyItem])
async def api_list_policies(db: DbConn) -> list[RelationshipPolicyItem]:
    """List all Layer-5 relationship policies (active and paused)."""
    return await list_policies(db)


@router.post("/policies", response_model=RelationshipPolicyItem, status_code=status.HTTP_201_CREATED)
async def api_create_policy(
    payload: PolicyCreateRequest, db: DbConn
) -> RelationshipPolicyItem:
    """Create a manual Layer-5 relationship policy (marked user_explicit)."""
    try:
        return await create_policy(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.patch("/policies/{policy_id}", response_model=RelationshipPolicyItem)
async def api_update_policy(
    policy_id: int, payload: PolicyUpdateRequest, db: DbConn
) -> RelationshipPolicyItem:
    """Update or toggle a Layer-5 relationship policy (marked user_explicit)."""
    try:
        updated = await update_policy(db, policy_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy not found.")
    return updated


@router.delete("/policies/{policy_id}")
async def api_delete_policy(policy_id: int, db: DbConn) -> dict[str, bool]:
    """Delete a Layer-5 relationship policy by ID."""
    deleted = await delete_policy(db, policy_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy not found.")
    return {"deleted": True}


@router.get("/export", response_model=MemoryExportResponse)
async def api_export_memory(db: DbConn) -> MemoryExportResponse:
    """Export active persona, L1 profile, brief, people, policies, and tombstone count as Markdown."""
    return await export_memory_markdown(db)


@router.post("/forget/plan", response_model=ForgetPlanResponse)
async def api_plan_forget(payload: ForgetPlanRequest, db: DbConn) -> ForgetPlanResponse:
    """Stage 1 read-only scan creating a 10-minute forget plan token."""
    try:
        result = await plan_forget_memory(db, topic=payload.topic, keywords=payload.keywords)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return ForgetPlanResponse.model_validate(result)


@router.post("/forget/execute", response_model=ForgetExecuteResponse)
async def api_execute_forget(payload: ForgetExecuteRequest, db: DbConn) -> ForgetExecuteResponse:
    """Stage 2 safe forget execution requiring confirmed=true."""
    result = await execute_forget_plan(
        db, plan_token=payload.plan_token, confirmed=payload.confirmed
    )
    return ForgetExecuteResponse.model_validate(result)


@router.get("/tombstones", response_model=TombstonesListResponse)
async def api_list_tombstones(db: DbConn) -> TombstonesListResponse:
    """List sanitized irreversible writeback-protection tombstones (zero plaintext)."""
    rows = await list_tombstones(db)
    items = [TombstoneItem.model_validate(r) for r in rows]
    return TombstonesListResponse(total=len(items), items=items)
