"""Pydantic v2 schemas for Annual Reviews, 12-question reflections, Goal Coach, and Review Goals."""

from typing import Any, Literal

from pydantic import BaseModel, Field

GoalType = Literal["annual_goal", "monthly_experiment", "keep_practice"]
GoalStatus = Literal["active", "completed", "adjusted", "dropped"]
GoalMissReason = Literal["optimistic", "priority", "external", "adjusted"]


class AnnualQuestionItem(BaseModel):
    id: str
    group_id: str
    title: str
    hint: str
    is_starter: bool = False


class AnnualQuestionGroup(BaseModel):
    group_id: str
    title: str
    subtitle: str
    starter_example: str
    questions: list[AnnualQuestionItem] = Field(default_factory=list)


class AnnualQuestionsCatalogResponse(BaseModel):
    total_questions: int
    starter_question_ids: list[str]
    groups: list[AnnualQuestionGroup]


class AnnualReviewGenerateRequest(BaseModel):
    start_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    end_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    persona_id: int | None = Field(default=None, ge=1)
    bypass_cache: bool = False


class AnnualAnswerEntry(BaseModel):
    question_id: str = Field(..., min_length=2, max_length=16)
    answer_md: str = Field(default="", max_length=8000)


class AnnualAnswersUpsertRequest(BaseModel):
    answers: list[AnnualAnswerEntry] = Field(default_factory=list)


class AnnualSynthesizeRequest(BaseModel):
    persona_id: int | None = Field(default=None, ge=1)


class ActionSuggestionItem(BaseModel):
    title: str = Field(..., min_length=1, max_length=80)
    goal_type: GoalType = "monthly_experiment"
    category: str = Field(default="life", max_length=48)
    why_note: str = Field(default="", max_length=240)


class GoalCoachRequest(BaseModel):
    target_year: int = Field(..., ge=2000, le=2100)
    title: str = Field(..., min_length=1, max_length=160)
    category: str = Field(default="life", max_length=48)
    goal_type: GoalType = "annual_goal"
    why_note: str = Field(default="", max_length=1000)
    persona_id: int | None = Field(default=None, ge=1)


class GoalCoachStep(BaseModel):
    title: str = Field(..., min_length=1, max_length=80)
    goal_type: GoalType = "monthly_experiment"
    category: str = Field(default="life", max_length=48)
    why_note: str = Field(default="", max_length=240)
    suggested_check_in_days: int = Field(default=30, ge=7, le=365)


class GoalCoachResponse(BaseModel):
    coach_comment: str
    refined_title: str
    refined_why_note: str
    suggested_steps: list[GoalCoachStep] = Field(default_factory=list)


class ReviewGoalCreate(BaseModel):
    target_year: int = Field(..., ge=2000, le=2100)
    title: str = Field(..., min_length=1, max_length=160)
    category: str = Field(default="life", max_length=48)
    goal_type: GoalType = "annual_goal"
    why_note: str = Field(default="", max_length=1000)
    check_in_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    status: GoalStatus = "active"
    miss_reason: GoalMissReason | None = None
    reflection_note: str = Field(default="", max_length=2000)


class ReviewGoalUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    category: str | None = Field(default=None, max_length=48)
    goal_type: GoalType | None = None
    why_note: str | None = Field(default=None, max_length=1000)
    check_in_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    status: GoalStatus | None = None
    miss_reason: GoalMissReason | None = None
    reflection_note: str | None = Field(default=None, max_length=2000)


class ReviewGoalResponse(BaseModel):
    id: int
    target_year: int
    title: str
    category: str
    goal_type: GoalType
    why_note: str = ""
    check_in_date: str | None = None
    status: GoalStatus = "active"
    miss_reason: GoalMissReason | None = None
    reflection_note: str = ""
    linked_schedule_id: int | None = None
    linked_habit_id: int | None = None
    created_at: str
    updated_at: str


class GoalLinkScheduleRequest(BaseModel):
    remind_at: str | None = Field(
        default=None,
        description="ISO date or datetime (defaults to goal.check_in_date at 09:00)",
    )
    title: str | None = Field(default=None, max_length=160)


class GoalLinkHabitRequest(BaseModel):
    name: str | None = Field(default=None, max_length=80)
    frequency_type: Literal["daily", "weekly"] = "daily"
    target_per_day: int = Field(default=1, ge=1, le=20)
    target_per_week: int | None = Field(default=None, ge=1, le=7)
    icon: str = Field(default="🎯", max_length=12)
    unit: str = Field(default="次", max_length=20)


class AnnualReviewListItem(BaseModel):
    id: int
    review_year: int
    start_date: str
    end_date: str
    persona_id: int | None = None
    answered_count: int = 0
    generated_at: str
    updated_at: str


class AnnualReviewResponse(BaseModel):
    id: int
    review_year: int
    start_date: str
    end_date: str
    persona_id: int | None = None
    persona_name: str | None = None
    stats: dict[str, Any] = Field(default_factory=dict)
    ai_summary: dict[str, Any] = Field(default_factory=dict)
    companion_letter: str = ""
    reflection_synthesis_md: str = ""
    action_suggestions: list[ActionSuggestionItem] = Field(default_factory=list)
    answers: dict[str, str] = Field(default_factory=dict)
    answered_count: int = 0
    question_clues: dict[str, list[str]] = Field(default_factory=dict)
    goals_current_year: list[ReviewGoalResponse] = Field(default_factory=list)
    goals_next_year: list[ReviewGoalResponse] = Field(default_factory=list)
    generated_at: str
    updated_at: str


class AnnualReviewExportResponse(BaseModel):
    review_year: int
    filename: str
    markdown: str
