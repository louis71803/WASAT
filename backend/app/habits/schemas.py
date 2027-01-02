"""Pydantic v2 schemas for habit tracking, check-in logs, streaks, and heatmap data."""

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
LogSchemaHint = Literal["general", "reading", "workout", "study", "custom"]


class HabitCreate(BaseModel):
    """Payload to create a new tracked habit."""

    name: str = Field(..., min_length=1, max_length=60)
    icon: str = Field(default="✨", min_length=1, max_length=16)
    color: str = Field(default="#22C55E")
    unit: str = Field(default="次", min_length=1, max_length=20)
    target_per_day: int = Field(default=1, ge=1, le=10000)
    frequency_type: str = Field(default="daily", description="'daily' or 'weekly'")
    target_per_week: int | None = Field(default=None, ge=1, le=7, description="Target active days per week (1-7)")
    end_date: str | None = Field(default=None, description="Optional target end date YYYY-MM-DD")
    log_schema_hint: LogSchemaHint = Field(default="general")
    total_target: float | None = Field(default=None, gt=0.0, le=1_000_000.0)
    initial_progress: float = Field(default=0.0, ge=0.0, le=1_000_000.0)

    @field_validator("name", "icon", "unit")
    @classmethod
    def strip_non_empty(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field must not be empty")
        return cleaned

    @field_validator("color")
    @classmethod
    def validate_hex_color(cls, v: str) -> str:
        cleaned = v.strip()
        if not HEX_COLOR_RE.match(cleaned):
            raise ValueError("Color must be a 6-digit hex code like #22C55E")
        return cleaned.upper()

    @field_validator("end_date")
    @classmethod
    def validate_end_date(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        cleaned = v.strip()
        if not ISO_DATE_RE.match(cleaned):
            raise ValueError("end_date must be YYYY-MM-DD")
        return cleaned


class HabitUpdate(BaseModel):
    """Partial update payload for an existing habit."""

    name: str | None = Field(default=None, min_length=1, max_length=60)
    icon: str | None = Field(default=None, min_length=1, max_length=16)
    color: str | None = None
    unit: str | None = Field(default=None, min_length=1, max_length=20)
    target_per_day: int | None = Field(default=None, ge=1, le=10000)
    frequency_type: str | None = None
    target_per_week: int | None = Field(default=None, ge=1, le=7)
    end_date: str | None = Field(default=None, description="Optional YYYY-MM-DD or empty to clear")
    archived: bool | None = None
    log_schema_hint: LogSchemaHint | None = None
    total_target: float | None = Field(default=None, gt=0.0, le=1_000_000.0)
    initial_progress: float | None = Field(default=None, ge=0.0, le=1_000_000.0)

    @field_validator("name", "icon", "unit")
    @classmethod
    def strip_optional(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field must not be empty")
        return cleaned

    @field_validator("color")
    @classmethod
    def validate_optional_color(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if not HEX_COLOR_RE.match(cleaned):
            raise ValueError("Color must be a 6-digit hex code like #22C55E")
        return cleaned.upper()

    @field_validator("end_date")
    @classmethod
    def validate_optional_end_date(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        cleaned = v.strip()
        if not ISO_DATE_RE.match(cleaned):
            raise ValueError("end_date must be YYYY-MM-DD")
        return cleaned


class HabitResponse(BaseModel):
    """Habit overview including today's progress, log IDs for undo, and streaks."""

    id: int
    name: str
    icon: str
    color: str
    unit: str
    target_per_day: int
    frequency_type: str = "daily"
    target_per_week: int | None = None
    week_count: int = 0
    streak_unit: str = "day"
    end_date: str | None = None
    archived: bool
    created_at: str
    log_schema_hint: str = "general"
    total_target: float | None = None
    initial_progress: float = 0.0
    completed_at: str | None = None
    today_count: int = 0
    today_amount: float = 0.0
    today_checked_in: bool = False
    today_goal_met: bool = False
    today_log_ids: list[int] = Field(default_factory=list)
    current_streak: int = 0
    longest_streak: int = 0
    total_progress: float = 0.0
    progress_pct: float | None = None
    suggested_today: int | None = None
    suggested_tomorrow: int | None = None
    estimated_finish_date: str | None = None
    is_total_completed: bool = False


class HabitLogCreate(BaseModel):
    """Payload to record a habit check-in."""

    count: int = Field(default=1, ge=1, le=10000)
    log_date: str | None = Field(default=None, description="Optional YYYY-MM-DD in user timezone")
    note: str = Field(default="", max_length=200)

    @field_validator("log_date")
    @classmethod
    def validate_log_date(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        cleaned = v.strip()
        if not ISO_DATE_RE.match(cleaned):
            raise ValueError("log_date must be YYYY-MM-DD")
        return cleaned


class HabitLogResponse(BaseModel):
    """Response returned after recording a habit check-in."""

    id: int
    habit_id: int
    habit_name: str
    log_date: str
    count: int
    note: str
    created_at: str
    today_total: int
    target_per_day: int
    current_streak: int
    longest_streak: int


class HeatmapDetailItem(BaseModel):
    """Per-habit contribution breakdown inside a single heatmap day cell."""

    habit_id: int
    habit_name: str
    icon: str
    color: str
    count: int
    unit: str


class HeatmapDayCell(BaseModel):
    """Single day cell in the GitHub-style contribution heatmap."""

    date: str
    count: int
    level: int = Field(..., ge=0, le=4)
    details: list[HeatmapDetailItem] = Field(default_factory=list)


class HeatmapResponse(BaseModel):
    """Aggregated heatmap response over the requested trailing days window."""

    days: int
    start_date: str
    end_date: str
    habit_id: int | None = None
    total_logs: int
    active_days: int
    max_streak: int
    cells: list[HeatmapDayCell]
