"""FastAPI router for scheduler, Pomodoro, and timeline endpoints."""

from typing import Annotated, Literal

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.database import get_db
from app.scheduler.pomodoro import pomodoro_manager
from app.scheduler.schemas import (
    PomodoroStartRequest,
    PomodoroStatusResponse,
    ScheduleItemCreate,
    ScheduleItemResponse,
    ScheduleItemUpdate,
    TimelineResponse,
)
from app.scheduler.service import (
    create_schedule_item,
    delete_schedule_item,
    get_schedule_item,
    get_timeline_view,
    list_schedule_items,
    update_schedule_item,
)

router = APIRouter(tags=["scheduler"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


# --- Schedule Items CRUD (/api/v1/scheduler/items) ---


@router.post("/api/v1/scheduler/items", response_model=ScheduleItemResponse, status_code=status.HTTP_201_CREATED)
async def add_schedule_item(item: ScheduleItemCreate, db: DbConn) -> ScheduleItemResponse:
    """Create a new schedule, todo, or reminder item."""
    return await create_schedule_item(db, item)


@router.get("/api/v1/scheduler/items", response_model=list[ScheduleItemResponse])
async def get_schedule_items(
    db: DbConn,
    kind: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    within_days: Annotated[int | None, Query(ge=0, le=3650)] = 30,
) -> list[ScheduleItemResponse]:
    """List schedule items with optional kind, status, and 30-day upcoming window filter."""
    return await list_schedule_items(
        db,
        kind=kind,
        status=status_filter,
        within_days=within_days,
    )


@router.get("/api/v1/scheduler/items/{item_id}", response_model=ScheduleItemResponse)
async def read_schedule_item(item_id: int, db: DbConn) -> ScheduleItemResponse:
    """Fetch single schedule item by ID."""
    item = await get_schedule_item(db, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Schedule item not found")
    return item


@router.patch("/api/v1/scheduler/items/{item_id}", response_model=ScheduleItemResponse)
async def patch_schedule_item(item_id: int, patch: ScheduleItemUpdate, db: DbConn) -> ScheduleItemResponse:
    """Partially update a schedule item."""
    updated = await update_schedule_item(db, item_id, patch)
    if not updated:
        raise HTTPException(status_code=404, detail="Schedule item not found")
    return updated


@router.delete("/api/v1/scheduler/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_schedule_item(item_id: int, db: DbConn) -> None:
    """Delete a schedule item by ID."""
    deleted = await delete_schedule_item(db, item_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Schedule item not found")


# --- Pomodoro Endpoints (/api/v1/scheduler/pomodoro/*) ---


@router.post("/api/v1/scheduler/pomodoro/start", response_model=PomodoroStatusResponse)
async def start_pomodoro(req: PomodoroStartRequest, db: DbConn) -> PomodoroStatusResponse:
    """Start or restart a Pomodoro focus session."""
    return await pomodoro_manager.start(req.task_title, req.duration_sec, db=db)


@router.post("/api/v1/scheduler/pomodoro/pause", response_model=PomodoroStatusResponse)
async def pause_pomodoro() -> PomodoroStatusResponse:
    """Pause currently running Pomodoro session."""
    return await pomodoro_manager.pause()


@router.post("/api/v1/scheduler/pomodoro/resume", response_model=PomodoroStatusResponse)
async def resume_pomodoro() -> PomodoroStatusResponse:
    """Resume paused Pomodoro session."""
    return await pomodoro_manager.resume()


@router.post("/api/v1/scheduler/pomodoro/stop", response_model=PomodoroStatusResponse)
async def stop_pomodoro() -> PomodoroStatusResponse:
    """Abort/stop running Pomodoro session."""
    return await pomodoro_manager.stop()


@router.get("/api/v1/scheduler/pomodoro/current", response_model=PomodoroStatusResponse)
async def get_current_pomodoro() -> PomodoroStatusResponse:
    """Get current Pomodoro state and progress."""
    return pomodoro_manager.get_status()


# --- Timeline Aggregation (/api/v1/timeline) ---


@router.get("/api/v1/timeline", response_model=TimelineResponse)
async def read_timeline(
    db: DbConn,
    view: Annotated[Literal["day", "week", "month"], Query()] = "day",
    target_date: Annotated[str | None, Query(alias="date")] = None,
) -> TimelineResponse:
    """Aggregate day/week/month schedule items and Pomodoro focus history."""
    return await get_timeline_view(db, view=view, date_str=target_date)
