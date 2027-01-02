"""Pydantic v2 schemas for habit_entries journal notes and growth statistics."""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.habits.schemas import HabitResponse

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
EntrySource = Literal["web", "chat", "discord"]


class HabitEntryCreate(BaseModel):
    """Payload to log a rich habit entry (supports delta amount or absolute progress_to)."""

    amount: float | None = Field(default=None, ge=0.0, le=100_000.0)
    progress_to: float | None = Field(default=None, ge=0.0, le=1_000_000.0)
    log_date: str | None = Field(default=None, description="Optional YYYY-MM-DD in user timezone")
    summary: str = Field(default="", max_length=200)
    content_md: str = Field(default="", max_length=12_000)
    metrics: dict[str, Any] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)
    source: EntrySource = "web"

    @field_validator("log_date")
    @classmethod
    def validate_log_date(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        cleaned = v.strip()
        if not ISO_DATE_RE.match(cleaned):
            raise ValueError("log_date must be YYYY-MM-DD")
        return cleaned

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, v: list[str]) -> list[str]:
        out: list[str] = []
        for item in v[:12]:
            clean = str(item).strip()[:32]
            if clean and clean not in out:
                out.append(clean)
        return out


class HabitEntryUpdate(BaseModel):
    """Partial update payload for an existing habit_entries row."""

    amount: float | None = Field(default=None, ge=0.0, le=100_000.0)
    log_date: str | None = Field(default=None)
    summary: str | None = Field(default=None, max_length=200)
    content_md: str | None = Field(default=None, max_length=12_000)
    metrics: dict[str, Any] | None = None
    tags: list[str] | None = None

    @field_validator("log_date")
    @classmethod
    def validate_log_date(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        cleaned = v.strip()
        if not ISO_DATE_RE.match(cleaned):
            raise ValueError("log_date must be YYYY-MM-DD")
        return cleaned

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        out: list[str] = []
        for item in v[:12]:
            clean = str(item).strip()[:32]
            if clean and clean not in out:
                out.append(clean)
        return out


class HabitEntryResponse(BaseModel):
    """Serialized habit_entries record."""

    id: int
    habit_id: int
    habit_log_id: int | None = None
    log_date: str
    amount: float
    summary: str = ""
    content_md: str = ""
    metrics: dict[str, Any] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)
    source: str = "web"
    created_at: str
    updated_at: str


class HabitEntryCreateResponse(BaseModel):
    """Response returned after creating a habit entry, including updated habit pace metrics."""

    entry: HabitEntryResponse
    habit: HabitResponse
    amount_logged: float


class WeeklyTrendPoint(BaseModel):
    """Single week bar in the 8-week habit growth trend chart."""

    week_label: str
    week_start: str
    total_amount: float
    entry_count: int
    active_days: int


class MetricSeriesPoint(BaseModel):
    """Single numeric data point extracted from habit_entries.metrics_json."""

    date: str
    value: float
    summary: str = ""


class MetricSeries(BaseModel):
    """Auto-discovered numeric metric series (e.g. weight_kg, distance_km, pages)."""

    key: str
    latest_value: float
    max_value: float
    min_value: float
    points: list[MetricSeriesPoint] = Field(default_factory=list)


class HabitGrowthStatsResponse(BaseModel):
    """Aggregated growth metrics, 8-week trend, and numeric metric curves for a habit."""

    habit_id: int
    habit_name: str
    unit: str
    total_amount: float
    total_progress: float
    total_target: float | None = None
    progress_pct: float | None = None
    total_entries: int
    active_days: int
    current_streak: int
    longest_streak: int
    weekly_trend: list[WeeklyTrendPoint] = Field(default_factory=list)
    metric_series: list[MetricSeries] = Field(default_factory=list)
