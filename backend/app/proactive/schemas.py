"""Pydantic v2 schemas for proactive companion rules, quiet hours, worker LLM, and trigger results."""

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.core.schema_ddl_memory import DEFAULT_DESK_WHITELIST_KEYWORDS

RuleType = Literal[
    "hydration",
    "stretch",
    "checkin",
    "finance_review",
    "weekly_review",
    "monthly_review",
    "habit_nudge",
    "custom",
]

TriggerType = Literal["interval", "daily", "weekly", "monthly", "cron"]
DayOfWeek = Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
HHMM_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class ProactiveConfigResponse(BaseModel):
    """Global proactive companion configuration."""

    proactive_enabled: bool = True
    feature_proactive_enabled: bool = True
    feature_reviews_enabled: bool = True
    quiet_start: str = "23:00"
    quiet_end: str = "08:00"
    worker_provider_id: int | None = None
    desk_whitelist_keywords: str = DEFAULT_DESK_WHITELIST_KEYWORDS
    open_loop_opportunistic_care_enabled: bool = True
    last_llm_error: str | None = None


class ProactiveConfigUpdate(BaseModel):
    """Payload to update global proactive companion settings."""

    proactive_enabled: bool | None = None
    quiet_start: str | None = None
    quiet_end: str | None = None
    worker_provider_id: int | None = None
    desk_whitelist_keywords: str | None = Field(default=None, max_length=1000)
    open_loop_opportunistic_care_enabled: bool | None = None

    @field_validator("quiet_start", "quiet_end")
    @classmethod
    def validate_hhmm(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if not HHMM_RE.match(cleaned):
            raise ValueError("Time must be in HH:MM (24-hour) format, e.g. 23:00")
        return cleaned


class ProactiveRuleCreate(BaseModel):
    """Payload to create a proactive companion or review rule."""

    name: str = Field(..., min_length=1, max_length=80)
    rule_type: RuleType = "custom"
    trigger_type: TriggerType = "daily"
    interval_minutes: int | None = Field(default=60, ge=5, le=1440)
    time_of_day: str | None = Field(default="15:00")
    day_of_week: DayOfWeek | None = Field(default="sun")
    day_of_month: int | None = Field(default=1, ge=1, le=28)
    cron_expr: str | None = Field(default=None, max_length=100)
    prompt_hint: str = Field(default="", max_length=600)
    enabled: bool = False
    desk_only: bool = False

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Rule name cannot be empty")
        return cleaned

    @field_validator("time_of_day")
    @classmethod
    def check_time_of_day(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        cleaned = v.strip()
        if not HHMM_RE.match(cleaned):
            raise ValueError("time_of_day must be HH:MM")
        return cleaned


class ProactiveRuleUpdate(BaseModel):
    """Partial update payload for a proactive rule."""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    rule_type: RuleType | None = None
    trigger_type: TriggerType | None = None
    interval_minutes: int | None = Field(default=None, ge=5, le=1440)
    time_of_day: str | None = None
    day_of_week: DayOfWeek | None = None
    day_of_month: int | None = Field(default=None, ge=1, le=28)
    cron_expr: str | None = Field(default=None, max_length=100)
    prompt_hint: str | None = Field(default=None, max_length=600)
    enabled: bool | None = None
    desk_only: bool | None = None

    @field_validator("time_of_day")
    @classmethod
    def check_optional_hhmm(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        cleaned = v.strip()
        if not HHMM_RE.match(cleaned):
            raise ValueError("time_of_day must be HH:MM")
        return cleaned


class ProactiveRuleResponse(BaseModel):
    """Response model for a proactive rule."""

    id: int
    name: str
    rule_type: str
    trigger_type: str
    interval_minutes: int | None = None
    time_of_day: str | None = None
    day_of_week: str | None = None
    day_of_month: int | None = None
    cron_expr: str | None = None
    prompt_hint: str
    enabled: bool
    desk_only: bool = False
    last_triggered_at: str | None = None
    created_at: str
    updated_at: str


class ProactiveTriggerResponse(BaseModel):
    """Result of triggering a proactive rule."""

    status: Literal["triggered", "skipped"]
    reason: str = ""
    skipped_reason: str | None = None
    rule_id: int
    rule_name: str
    notification_id: int | None = None
    conversation_id: int | None = None
    message_id: int | None = None
    content: str = ""
