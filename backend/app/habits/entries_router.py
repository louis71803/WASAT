"""FastAPI router for /api/v1/habits/{habit_id}/entries, stats, and completion archive."""

from typing import Annotated

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.core.database import get_db
from app.habits.entries_schemas import (
    HabitEntryCreate,
    HabitEntryCreateResponse,
    HabitEntryResponse,
    HabitEntryUpdate,
    HabitGrowthStatsResponse,
)
from app.habits.entries_service import (
    archive_habit_completed,
    create_habit_entry,
    delete_habit_entry,
    get_habit_growth_stats,
    list_habit_entries,
    update_habit_entry,
)
from app.habits.schemas import HabitResponse

router = APIRouter(prefix="/api/v1/habits", tags=["habits"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.post("/{habit_id}/entries", response_model=HabitEntryCreateResponse, status_code=status.HTTP_201_CREATED)
async def add_habit_entry(
    habit_id: int,
    payload: HabitEntryCreate,
    db: DbConn,
) -> HabitEntryCreateResponse:
    """Log a rich habit entry (supports delta amount or progress_to) with 1:1 habit_logs sync."""
    try:
        created = await create_habit_entry(db, habit_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if not created:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Habit not found")
    return created


@router.get("/{habit_id}/entries", response_model=list[HabitEntryResponse])
async def read_habit_entries(
    habit_id: int,
    db: DbConn,
    keyword: Annotated[str | None, Query()] = None,
    days: Annotated[int | None, Query(ge=1, le=3650)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[HabitEntryResponse]:
    """List habit notes/entries newest-first with optional keyword and trailing day filters."""
    return await list_habit_entries(db, habit_id, keyword=keyword, days=days, limit=limit)


@router.patch("/entries/{entry_id}", response_model=HabitEntryResponse)
async def patch_habit_entry(
    entry_id: int,
    patch: HabitEntryUpdate,
    db: DbConn,
) -> HabitEntryResponse:
    """Edit a habit entry and keep its paired habit_logs record synchronized."""
    updated = await update_habit_entry(db, entry_id, patch)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Habit entry not found")
    return updated


@router.delete("/entries/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_habit_entry(entry_id: int, db: DbConn) -> Response:
    """Delete a habit entry and its paired habit_logs record."""
    deleted = await delete_habit_entry(db, entry_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Habit entry not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{habit_id}/stats", response_model=HabitGrowthStatsResponse)
async def read_habit_stats(
    habit_id: int,
    db: DbConn,
    weeks: Annotated[int, Query(ge=2, le=26)] = 8,
) -> HabitGrowthStatsResponse:
    """Return 8-week trend bars and auto-discovered metrics_json curves for a habit."""
    stats = await get_habit_growth_stats(db, habit_id, weeks=weeks)
    if not stats:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Habit not found")
    return stats


@router.post("/{habit_id}/archive", response_model=HabitResponse)
async def post_archive_habit_completed(habit_id: int, db: DbConn) -> HabitResponse:
    """Archive a completed finite-target habit, recording completed_at while preserving all notes."""
    archived = await archive_habit_completed(db, habit_id)
    if not archived:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Habit not found")
    return archived
