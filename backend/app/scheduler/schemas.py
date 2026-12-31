"""Pydantic v2 schemas for scheduler items, timeline aggregation, and Pomodoro sessions."""

from typing import Literal

from pydantic import BaseModel, Field


class ScheduleItemBase(BaseModel):
    """Base fields for schedule/todo/reminder items."""

    kind: Literal["schedule", "todo", "reminder"] = Field(
        default="schedule",
        description="Kind of item: schedule, todo, or reminder",
    )
    title: str = Field(..., min_length=1, max_length=120, description="Item title")
    description: str = Field(default="", max_length=500, description="Optional description")
    category: str = Field(default="general", max_length=64, description="Category tag")
    start_at: str | None = Field(default=None, description="ISO timestamp YYYY-MM-DDTHH:MM:SS")
    end_at: str | None = Field(default=None, description="ISO timestamp YYYY-MM-DDTHH:MM:SS")
    status: Literal["pending", "done", "cancelled"] = Field(
        default="pending",
        description="Execution status",
    )
    remind_at: str | None = Field(default=None, description="ISO timestamp for trigger notification")
    max_delay_hours: int = Field(
        default=2,
        ge=1,
        le=72,
        description="Expiration window in hours to prevent late spam triggers",
    )


class ScheduleItemCreate(ScheduleItemBase):
    """Payload for creating a new schedule/todo/reminder item."""



class ScheduleItemUpdate(BaseModel):
    """Payload for updating an existing schedule item."""

    kind: Literal["schedule", "todo", "reminder"] | None = None
    title: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = None
    category: str | None = None
    start_at: str | None = None
    end_at: str | None = None
    status: Literal["pending", "done", "cancelled"] | None = None
    remind_at: str | None = None
    max_delay_hours: int | None = Field(default=None, ge=1, le=72)


class ScheduleItemResponse(ScheduleItemBase):
    """Response model for a schedule item."""

    id: int
    notified_at: str | None = None
    created_at: str
    synced_providers: list[str] = Field(default_factory=list)


class TimelineEventItem(BaseModel):
    """Single event item in the timeline view."""

    id: int
    source_type: Literal["schedule", "todo", "reminder", "pomodoro"]
    title: str
    category: str
    status: str
    start_at: str | None = None
    end_at: str | None = None
    duration_min: int = 0
    is_all_day: bool = False
    synced_providers: list[str] = Field(default_factory=list)


class TimelineCategoryStat(BaseModel):
    """Aggregated category statistics for timeline views."""

    category: str
    total_minutes: int
    count: int
    pct: int
    top_titles: list[str] = Field(default_factory=list)


class TimelineResponse(BaseModel):
    """Response model for GET /api/v1/timeline."""

    view: Literal["day", "week", "month"]
    target_date: str
    start_date: str
    end_date: str
    total_events: int
    completed_events: int
    total_focus_minutes: int
    category_stats: list[TimelineCategoryStat]
    events: list[TimelineEventItem]


class PomodoroStartRequest(BaseModel):
    """Payload for POST /api/v1/scheduler/pomodoro/start."""

    task_title: str = Field(default="Focus Session", min_length=1, max_length=120)
    duration_sec: int = Field(default=1500, ge=60, le=7200, description="Duration in seconds (e.g. 1500 for 25m)")


class PomodoroStatusResponse(BaseModel):
    """Response model for Pomodoro timer status."""

    session_id: int | None = None
    task_title: str
    duration_sec: int
    elapsed_sec: int
    remaining_sec: int
    progress_pct: int
    status: Literal["idle", "running", "paused", "completed", "aborted"]
    started_at: str | None = None
    ended_at: str | None = None
