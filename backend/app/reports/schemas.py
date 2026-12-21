"""Pydantic v2 schemas for monthly aggregated reports."""

from typing import Any

from pydantic import BaseModel, Field


class ReportCurrencyStat(BaseModel):
    """Financial breakdown grouped by a single currency."""

    currency: str
    total_spent: float
    total_income: float
    net_savings: float
    top_categories: list[dict[str, Any]] = Field(default_factory=list)
    change_vs_last_month_pct: float | None = None


class ReportFocusStat(BaseModel):
    """Aggregated Pomodoro focus session metrics for the month."""

    total_sessions: int
    total_minutes: int
    completed_schedules_count: int
    completed_todos_count: int
    top_focus_tasks: list[dict[str, Any]] = Field(default_factory=list)


class ReportHabitStat(BaseModel):
    """Single habit completion metric for the month."""

    habit_id: int
    name: str
    icon: str
    frequency_type: str
    target_description: str
    actual_count: int
    target_count: int
    completion_pct: float


class MonthlyReportMetrics(BaseModel):
    """Structured read-only metrics aggregated across domains."""

    month: str
    firefly_available: bool = False
    financial_stats: list[ReportCurrencyStat] = Field(default_factory=list)
    focus_stats: ReportFocusStat
    habits_stats: list[ReportHabitStat] = Field(default_factory=list)
    overall_habit_pct: float = 0.0
    diary_summary: dict[str, Any] | None = None
    attachments: dict[str, Any] | None = None


class MonthlyReportResponse(BaseModel):
    """Full monthly report response."""

    id: int
    report_month: str
    metrics: MonthlyReportMetrics
    summary_md: str
    generated_at: str
    pushed_at: str | None = None


class MonthlyReportListItem(BaseModel):
    """Summary item for monthly reports list."""

    id: int
    report_month: str
    generated_at: str
    pushed_at: str | None = None
    overall_habit_pct: float = 0.0
    firefly_available: bool = False
