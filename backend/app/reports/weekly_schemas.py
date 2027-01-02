"""Pydantic v2 schemas for M15L Interactive 5-Minute Weekly Review & Todo Triage."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

TriageActionType = Literal["complete", "update", "postpone", "delete", "keep"]
GoalProposalAction = Literal["keep_on_track", "adjust_pace", "update_note", "mark_done"]
GoalProposalStatus = Literal["pending", "approved", "dismissed"]


class WeeklyTriageProposal(BaseModel):
    schedule_id: int
    title: str
    description: str = ""
    kind: str = "todo"
    due_or_created: str = ""
    overdue_days: int = 0
    suggested_action: TriageActionType = "keep"
    suggested_title: str | None = None
    suggested_description: str | None = None
    suggested_date: str | None = None
    reason: str = ""
    applied_action: TriageActionType | None = None


class WeeklyGoalProposal(BaseModel):
    goal_id: int
    goal_title: str
    parent_title: str | None = None
    suggested_action: GoalProposalAction = "keep_on_track"
    suggested_note: str | None = None
    suggested_progress: int | None = None
    anchor_check: str = Field(default="", max_length=320)
    status: GoalProposalStatus = "pending"


class WeeklyHabitStat(BaseModel):
    habit_id: int
    name: str
    icon: str = "✨"
    unit: str = "次"
    frequency_type: str = "daily"
    week_checkins: int = 0
    week_amount: float = 0.0
    week_target: int = 7
    completion_pct: int = 0
    current_streak: int = 0
    total_progress: float = 0.0
    total_target: float | None = None
    progress_pct: float | None = None


class WeeklyHabitEntryHighlight(BaseModel):
    entry_id: int
    habit_id: int
    habit_name: str
    habit_icon: str = "✨"
    unit: str = "次"
    log_date: str
    amount: float
    summary: str = ""
    content_md: str = ""
    metrics: dict[str, Any] = Field(default_factory=dict)
    total_progress: float | None = None
    total_target: float | None = None
    progress_pct: float | None = None


class WeeklyNextItem(BaseModel):
    id: int
    kind: str
    title: str
    category: str = "general"
    start_at: str | None = None
    remind_at: str | None = None
    status: str = "pending"


class WeeklyStatsBundle(BaseModel):
    completed_schedules: int = 0
    completed_todos: int = 0
    pomodoro_sessions: int = 0
    pomodoro_minutes: int = 0
    habit_stats: list[WeeklyHabitStat] = Field(default_factory=list)
    habit_entry_highlights: list[WeeklyHabitEntryHighlight] = Field(default_factory=list)
    active_goals_tree: list[dict[str, Any]] = Field(default_factory=list)


class WeeklyReviewListItem(BaseModel):
    id: int
    week_id: str
    start_date: str
    end_date: str
    persona_id: int | None = None
    has_summary: bool = False
    has_reflection: bool = False
    updated_at: str


class WeeklyReviewOut(BaseModel):
    id: int
    week_id: str
    start_date: str
    end_date: str
    persona_id: int | None = None
    persona_name: str | None = None
    stats: WeeklyStatsBundle = Field(default_factory=WeeklyStatsBundle)
    triage_proposals: list[WeeklyTriageProposal] = Field(default_factory=list)
    goal_proposals: list[WeeklyGoalProposal] = Field(default_factory=list)
    next_week_preview: list[WeeklyNextItem] = Field(default_factory=list)
    companion_summary: str = ""
    user_reflection: str = ""
    created_at: str
    updated_at: str


class WeeklyGenerateRequest(BaseModel):
    persona_id: int | None = Field(default=None, ge=1)


class WeeklyReflectionUpdateRequest(BaseModel):
    user_reflection: str = Field(default="", max_length=4000)
    create_next_week_todo: bool = False
    todo_title: str | None = Field(default=None, max_length=160)


class WeeklyTriageActionItem(BaseModel):
    schedule_id: int = Field(..., ge=1)
    action: TriageActionType
    title: str | None = Field(default=None, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    postpone_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class WeeklyTriageApplyRequest(BaseModel):
    actions: list[WeeklyTriageActionItem] = Field(default_factory=list, max_length=30)


class WeeklyTriageApplyResponse(BaseModel):
    applied_count: int
    failed_ids: list[int] = Field(default_factory=list)
    review: WeeklyReviewOut


class WeeklyGoalApplyRequest(BaseModel):
    proposal_index: int = Field(..., ge=0)
    decision: Literal["approved", "dismissed"]
    custom_note: str | None = Field(default=None, max_length=1000)
    custom_progress: int | None = Field(default=None, ge=0, le=100000)
