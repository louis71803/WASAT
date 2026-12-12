"""FastAPI router for /api/v1/habits endpoints."""

from typing import Annotated

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.core.database import get_db
from app.habits.schemas import (
    HabitCreate,
    HabitLogCreate,
    HabitLogResponse,
    HabitResponse,
    HabitUpdate,
    HeatmapResponse,
)
from app.habits.service import (
    create_habit,
    delete_habit,
    delete_habit_log,
    get_habits_heatmap,
    list_habits,
    log_habit_checkin,
    update_habit,
)

router = APIRouter(prefix="/api/v1/habits", tags=["habits"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.get("", response_model=list[HabitResponse])
async def read_habits(
    db: DbConn,
    include_archived: Annotated[bool, Query()] = False,
) -> list[HabitResponse]:
    """List tracked habits with today's progress, today_log_ids, and streaks."""
    return await list_habits(db, include_archived=include_archived)


@router.post("", response_model=HabitResponse, status_code=status.HTTP_201_CREATED)
async def add_habit(payload: HabitCreate, db: DbConn) -> HabitResponse:
    """Create a new habit."""
    try:
        return await create_habit(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get("/heatmap", response_model=HeatmapResponse)
async def read_habits_heatmap(
    db: DbConn,
    days: Annotated[int, Query(ge=7, le=366)] = 365,
    habit_id: Annotated[int | None, Query()] = None,
) -> HeatmapResponse:
    """Return GitHub-style daily contribution cells (0..4) across all habits or a single habit."""
    return await get_habits_heatmap(db, days=days, habit_id=habit_id)


@router.patch("/{habit_id}", response_model=HabitResponse)
async def patch_habit(habit_id: int, patch: HabitUpdate, db: DbConn) -> HabitResponse:
    """Update a habit's metadata, target, or archived state."""
    try:
        updated = await update_habit(db, habit_id, patch)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Habit not found")
    return updated


@router.delete("/{habit_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_habit(habit_id: int, db: DbConn) -> Response:
    """Delete a habit and all of its check-in logs."""
    deleted = await delete_habit(db, habit_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Habit not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{habit_id}/log", response_model=HabitLogResponse, status_code=status.HTTP_201_CREATED)
async def record_habit_log(
    habit_id: int,
    db: DbConn,
    payload: HabitLogCreate | None = None,
) -> HabitLogResponse:
    """Record a habit check-in and publish HabitLoggedEvent."""
    req = payload or HabitLogCreate()
    logged = await log_habit_checkin(db, habit_id, req)
    if not logged:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Habit not found")
    return logged


@router.delete("/logs/{log_id}", status_code=status.HTTP_204_NO_CONTENT)
async def undo_habit_log(log_id: int, db: DbConn) -> Response:
    """Undo/delete a specific habit check-in log entry."""
    deleted = await delete_habit_log(db, log_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Habit log not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
