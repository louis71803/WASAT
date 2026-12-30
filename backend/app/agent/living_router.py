"""Standalone FastAPI router for Phase-4 living companion endpoints (open-loops, mood, lorebook)."""

from __future__ import annotations

from typing import Annotated, Any, Literal

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field

from app.agent import lorebook, open_loops, persona_state
from app.agent.persona import ensure_default_persona, get_active_persona_row
from app.core.config import get_settings
from app.core.database import get_db

router = APIRouter(prefix="/api/v1/agent", tags=["agent-living"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]
TimeSlotLiteral = Literal["", "morning", "afternoon", "evening", "late_night"]


class OpenLoopCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=60)
    context_note: str = Field(default="", max_length=180)
    category: Literal["work_study", "health", "relationship", "decision", "life"] = "life"
    follow_up_after_hours: int = Field(default=24, ge=1, le=336)
    expires_in_days: int = Field(default=14, ge=1, le=60)


class OpenLoopResolveRequest(BaseModel):
    resolution_note: str = Field(default="", max_length=180)


class MoodPingRequest(BaseModel):
    intensity: Literal[1, 2, 3] = 1
    expression: str | None = Field(default=None, max_length=32)


class LoreCreateRequest(BaseModel):
    persona_id: int | None = None
    title: str = Field(..., min_length=1, max_length=40)
    triggers: list[str] = Field(default_factory=list, max_length=12)
    time_slot: TimeSlotLiteral = ""
    content: str = Field(..., min_length=1, max_length=120)
    priority: int = Field(default=5, ge=1, le=10)
    enabled: bool = True


class LoreUpdateRequest(BaseModel):
    persona_id: int | None = None
    title: str | None = Field(default=None, min_length=1, max_length=40)
    triggers: list[str] | None = Field(default=None, max_length=12)
    time_slot: TimeSlotLiteral | None = None
    content: str | None = Field(default=None, min_length=1, max_length=120)
    priority: int | None = Field(default=None, ge=1, le=10)
    enabled: bool | None = None


@router.get("/open-loops")
async def get_open_loops(
    db: DbConn,
    status_filter: str = Query(default="active", alias="status"),
    limit: int = Query(default=20, ge=1, le=100),
) -> list[dict[str, Any]]:
    """List open-loop life events (default active = open + followed_up)."""
    return await open_loops.list_open_loops(db, status=status_filter, limit=limit)


@router.post("/open-loops", status_code=status.HTTP_201_CREATED)
async def post_open_loop(payload: OpenLoopCreateRequest, db: DbConn) -> dict[str, Any]:
    """Manually create an open-loop item linked to the active persona."""
    await ensure_default_persona(db)
    active = await get_active_persona_row(db)
    created = await open_loops.create_open_loop(
        db, title=payload.title, context_note=payload.context_note, category=payload.category,
        follow_up_after_hours=payload.follow_up_after_hours, expires_in_days=payload.expires_in_days,
        origin_persona_id=int(active["id"]) if active else None,
    )
    if created is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Open-loop blocked by forgotten topic tombstone or invalid title.")
    return created


@router.post("/open-loops/{loop_id}/resolve")
async def post_resolve_open_loop(loop_id: int, db: DbConn, payload: OpenLoopResolveRequest | None = None) -> dict[str, Any]:
    """One-click resolve an open-loop event."""
    updated = await open_loops.resolve_open_loop(db, loop_id, payload.resolution_note if payload is not None else "")
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Open loop not found")
    return updated


@router.delete("/open-loops/{loop_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_open_loop(loop_id: int, db: DbConn) -> Response:
    """Delete an open-loop event."""
    if not await open_loops.delete_open_loop(db, loop_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Open loop not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/personas/active/mood")
async def get_active_persona_mood(db: DbConn) -> dict[str, Any]:
    """Return active persona's unexpired mood residue and deterministic current life slice."""
    await ensure_default_persona(db)
    active = await get_active_persona_row(db)
    pid, pname = (int(active["id"]), str(active["name"])) if active else (1, "W.A.S.A.T.")
    pack_id = active.get("avatar_pack_id") if active else None
    tz_row = await (await db.execute("SELECT value FROM app_settings WHERE key = 'timezone'")).fetchone()
    tz_name = (str(tz_row["value"]).strip() if tz_row else "") or get_settings().wasat_timezone
    time_slot, life_slice = persona_state.get_persona_life_slice(pid, pname, pack_id, tz_name)
    return {
        "persona_id": pid, "persona_name": pname,
        "mood_residue": await persona_state.get_active_mood_residue(db, pid),
        "time_slot": time_slot, "life_slice": life_slice,
    }


@router.post("/personas/active/mood-ping")
async def post_active_persona_mood_ping(payload: MoodPingRequest, db: DbConn) -> dict[str, Any]:
    """Record short-lived 15m mood residue from 2.5D avatar poke interactions."""
    await ensure_default_persona(db)
    active = await get_active_persona_row(db)
    pid = int(active["id"]) if active else 1
    return await persona_state.record_poke_mood_ping(db, pid, intensity=payload.intensity, expression=payload.expression)


@router.get("/lore")
async def get_lore_entries(db: DbConn, persona_id: int | None = Query(default=None)) -> list[dict[str, Any]]:
    """List Lorebook entries (persona-specific plus shared NULL entries when persona_id provided)."""
    return await lorebook.list_lore_entries(db, persona_id=persona_id)


@router.post("/lore", status_code=status.HTTP_201_CREATED)
async def post_lore_entry(payload: LoreCreateRequest, db: DbConn) -> dict[str, Any]:
    """Create a Lorebook entry."""
    try:
        return await lorebook.create_lore_entry(
            db, persona_id=payload.persona_id, title=payload.title, triggers=payload.triggers,
            content=payload.content, time_slot=payload.time_slot, priority=payload.priority, enabled=payload.enabled,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.patch("/lore/{entry_id}")
async def patch_lore_entry(entry_id: int, payload: LoreUpdateRequest, db: DbConn) -> dict[str, Any]:
    """Partially update a Lorebook entry."""
    updated = await lorebook.update_lore_entry(db, entry_id, payload.model_dump(exclude_unset=True))
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lore entry not found")
    return updated


@router.delete("/lore/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_lore_entry(entry_id: int, db: DbConn) -> Response:
    """Delete a Lorebook entry."""
    if not await lorebook.delete_lore_entry(db, entry_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lore entry not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/lore/seed-twins")
async def post_seed_twins_lore(db: DbConn) -> dict[str, Any]:
    """Idempotently seed missing official Castor & Pollux preset Lorebook entries."""
    return {"seeded": await lorebook.seed_official_twins_lore_all(db)}
