"""Pydantic v2 schemas for monthly aggregated reports and system-correction reflections."""

from typing import Any

from pydantic import BaseModel, Field


class ReportCurrencyStat(BaseModel):
    """Financial breakdown grouped by a single active currency."""

    currency: str
    total_spent: float
    total_income: float
    net_savings: float
    top_categories: list[dict[str, Any]] = Field(default_factory=list)
    change_vs_last_month_pct: float | None = None
    is_low_base_comparison: bool = False
    change_vs_last_month_note: str | None = None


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


class MonthlyReflectionPayload(BaseModel):
    """Optional user system-correction notes persisted in monthly_reports.reflection_json."""

    milestones: list[str] = Field(default_factory=list)
    goal_checkins: list[dict[str, Any]] = Field(default_factory=list)
    stop_habit: str = Field(default="", max_length=500)
    strengthen_habit: str = Field(default="", max_length=500)
    free_note: str = Field(default="", max_length=4000)


class MonthlyReportMetrics(BaseModel):
    """Structured read-only metrics aggregated across domains (100% legacy-row compatible)."""

    month: str
    firefly_available: bool = False
    financial_stats: list[ReportCurrencyStat] = Field(default_factory=list)
    focus_stats: ReportFocusStat
    habits_stats: list[ReportHabitStat] = Field(default_factory=list)
    overall_habit_pct: float = 0.0
    diary_summary: dict[str, Any] | None = None
    attachments: dict[str, Any] | None = None
    consolidated_finance: dict[str, Any] | None = None
    system_audit: dict[str, Any] | None = None


class MonthlyReportGenerateRequest(BaseModel):
    """Optional request body for POST /api/v1/reports/monthly/generate."""

    month: str = Field(..., pattern=r"^\d{4}-\d{2}$")
    push: bool = False
    persona_id: int | None = None
    bypass_cache: bool = False


class MonthlyReportResponse(BaseModel):
    """Full monthly report response."""

    id: int
    report_month: str
    metrics: MonthlyReportMetrics
    summary_md: str
    generated_at: str
    pushed_at: str | None = None
    persona_id: int | None = None
    persona_name: str | None = None
    reflection: MonthlyReflectionPayload | None = None
    is_december_annual_recommended: bool = False


class MonthlyReportListItem(BaseModel):
    """Summary item for monthly reports list."""

    id: int
    report_month: str
    generated_at: str
    pushed_at: str | None = None
    overall_habit_pct: float = 0.0
    firefly_available: bool = False
    persona_id: int | None = None
    has_reflection: bool = False
