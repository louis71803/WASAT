"""Pydantic v2 schemas for 6x3 Parent-Child Review Goals and Reflection Anchors."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

LifeDomain = Literal[
    "career_study",
    "finance_assets",
    "health_energy",
    "self_growth",
    "relationships",
    "lifestyle_mind",
]
GoalNature = Literal["milestone", "habit", "exploration"]
GoalType = Literal["annual_goal", "monthly_experiment", "keep_practice"]
GoalStatus = Literal["active", "completed", "adjusted", "dropped"]
GoalMissReason = Literal["optimistic", "priority", "external", "adjusted"]


class GoalAdjustmentEntry(BaseModel):
    """Single audit record written whenever a user or Agent adjusts a goal."""

    at: str
    actor: Literal["user", "agent", "system", "weekly_review"] = "user"
    action: str = "update"
    reason: str = ""
    anchor_ref: str = ""


class LinkedHabitSummary(BaseModel):
    """Live progress snapshot from habits/enrichment for a goal linked to a habit."""

    habit_id: int
    name: str
    icon: str = "🎯"
    unit: str = "次"
    current_streak: int = 0
    streak_unit: Literal["day", "week"] = "day"
    today_checked_in: bool = False
    today_amount: float = 0.0
    target_per_day: int = 1
    total_progress: float = 0.0
    total_target: float | None = None
    progress_pct: float | None = None
    is_total_completed: bool = False


class ReviewGoalOut(BaseModel):
    """Backward-compatible Review Goal representation with 6x3 tree and habit enrichment."""

    id: int
    target_year: int
    parent_goal_id: int | None = None
    title: str
    category: str = "life"
    life_domain: LifeDomain = "self_growth"
    goal_type: GoalType = "annual_goal"
    goal_nature: GoalNature = "milestone"
    why_note: str = ""
    check_in_date: str | None = None
    status: GoalStatus = "active"
    miss_reason: GoalMissReason | None = None
    reflection_note: str = ""
    progress_current: int = 0
    progress_target: int = 1
    adjustment_log: list[GoalAdjustmentEntry] = Field(default_factory=list)
    linked_schedule_id: int | None = None
    linked_habit_id: int | None = None
    linked_habit_summary: LinkedHabitSummary | None = None
    children: list[ReviewGoalOut] = Field(default_factory=list)
    created_at: str
    updated_at: str


ReviewGoalOut.model_rebuild()


class ReviewGoalCreate(BaseModel):
    target_year: int = Field(..., ge=2000, le=2100)
    parent_goal_id: int | None = Field(default=None, ge=1)
    title: str = Field(..., min_length=1, max_length=160)
    category: str = Field(default="life", max_length=48)
    life_domain: LifeDomain | None = None
    goal_type: GoalType = "annual_goal"
    goal_nature: GoalNature | None = None
    why_note: str = Field(default="", max_length=1000)
    check_in_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    status: GoalStatus = "active"
    miss_reason: GoalMissReason | None = None
    reflection_note: str = Field(default="", max_length=2000)
    progress_current: int = Field(default=0, ge=0, le=100000)
    progress_target: int = Field(default=1, ge=1, le=100000)


class ReviewGoalUpdate(BaseModel):
    parent_goal_id: int | None = Field(default=None, ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=160)
    category: str | None = Field(default=None, max_length=48)
    life_domain: LifeDomain | None = None
    goal_type: GoalType | None = None
    goal_nature: GoalNature | None = None
    why_note: str | None = Field(default=None, max_length=1000)
    check_in_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    status: GoalStatus | None = None
    miss_reason: GoalMissReason | None = None
    reflection_note: str | None = Field(default=None, max_length=2000)
    progress_current: int | None = Field(default=None, ge=0, le=100000)
    progress_target: int | None = Field(default=None, ge=1, le=100000)
    adjustment_reason: str | None = Field(default=None, max_length=400)


class GoalChildCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=160)
    goal_type: GoalType = "monthly_experiment"
    goal_nature: GoalNature = "milestone"
    why_note: str = Field(default="", max_length=1000)
    check_in_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    progress_target: int = Field(default=1, ge=1, le=100000)


class GoalBatchTreeCreate(BaseModel):
    """Atomic payload for creating 1 North Star parent goal + 1..5 child actions."""

    target_year: int = Field(..., ge=2000, le=2100)
    title: str = Field(..., min_length=1, max_length=160)
    life_domain: LifeDomain = "self_growth"
    category: str | None = Field(default=None, max_length=48)
    goal_nature: GoalNature = "milestone"
    goal_type: GoalType = "annual_goal"
    why_note: str = Field(default="", max_length=1000)
    check_in_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    progress_target: int = Field(default=1, ge=1, le=100000)
    children: list[GoalChildCreate] = Field(default_factory=list, max_length=5)


class GoalReflectionAnchorOut(BaseModel):
    """Canonical slow-think reflection + companion letter + goal tree snapshot."""

    target_year: int
    source_review_year: int | None = None
    has_reflection_data: bool = False
    answers_count: int = 0
    has_companion_letter: bool = False
    has_reflection_synthesis: bool = False
    goals_count: int = 0
    summary_markdown: str = ""
