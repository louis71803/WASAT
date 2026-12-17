"""Pydantic v2 schemas for presence heartbeat, break settings, and active break control."""

from typing import Literal

from pydantic import BaseModel, Field

PresenceSource = Literal["host_agent", "browser"]
PresenceState = Literal["active", "idle", "away"]
BreakType = Literal["micro", "long"]
BreakAvatarAction = Literal["drink_water", "look_far", "stretch", "breathe"]
BreakAction = Literal["done", "snooze", "skip"]


class PresenceHeartbeatRequest(BaseModel):
    """Heartbeat frame sent by tools/presence_agent.py or Web browser fallback."""

    device_id: str = Field(default="unknown", max_length=120)
    os_type: str = Field(default="unknown", max_length=40)
    idle_sec: int = Field(default=0, ge=0, le=86400)
    is_fullscreen: bool = False
    source: PresenceSource = "host_agent"


class BreakConfig(BaseModel):
    """Persisted wellness break & presence engine configuration."""

    break_engine_enabled: bool = False
    presence_host_enabled: bool = False
    break_micro_interval_min: int = Field(default=20, ge=5, le=120)
    break_micro_duration_sec: int = Field(default=20, ge=10, le=120)
    break_long_interval_min: int = Field(default=60, ge=20, le=240)
    break_long_duration_sec: int = Field(default=300, ge=60, le=900)
    break_idle_pause_sec: int = Field(default=120, ge=30, le=600)
    break_idle_reset_sec: int = Field(default=300, ge=60, le=3600)
    break_snooze_min: int = Field(default=5, ge=1, le=30)
    break_pause_during_fullscreen: bool = False
    break_pause_during_pomodoro: bool = False
    break_pause_during_away_schedule: bool = True
    break_notify_discord: bool = False


class BreakConfigUpdate(BaseModel):
    """Partial update payload for PUT /api/v1/presence/config."""

    break_engine_enabled: bool | None = None
    presence_host_enabled: bool | None = None
    break_micro_interval_min: int | None = Field(default=None, ge=5, le=120)
    break_micro_duration_sec: int | None = Field(default=None, ge=10, le=120)
    break_long_interval_min: int | None = Field(default=None, ge=20, le=240)
    break_long_duration_sec: int | None = Field(default=None, ge=60, le=900)
    break_idle_pause_sec: int | None = Field(default=None, ge=30, le=600)
    break_idle_reset_sec: int | None = Field(default=None, ge=60, le=3600)
    break_snooze_min: int | None = Field(default=None, ge=1, le=30)
    break_pause_during_fullscreen: bool | None = None
    break_pause_during_pomodoro: bool | None = None
    break_pause_during_away_schedule: bool | None = None
    break_notify_discord: bool | None = None


class ActiveBreakResponse(BaseModel):
    """Active break snapshot exposed in /presence/status."""

    break_id: str
    notification_id: int | None = None
    break_type: BreakType
    title: str
    suggestion: str
    duration_sec: int
    remaining_sec: int
    progress_pct: int
    avatar_action: BreakAvatarAction
    started_at: str


class PresenceStatusResponse(BaseModel):
    """Current in-memory host/browser presence and break engine countdown status."""

    presence_state: PresenceState
    source: PresenceSource | None = None
    host_connected: bool = False
    device_id: str | None = None
    os_type: str | None = None
    idle_sec: int = 0
    is_fullscreen: bool = False
    last_heartbeat_at: str | None = None
    continuous_active_sec: int = 0
    next_micro_in_sec: int | None = None
    next_long_in_sec: int | None = None
    active_break: ActiveBreakResponse | None = None
    paused_reason: str | None = None
    config: BreakConfig


class BreakActionRequest(BaseModel):
    """User action on an active break."""

    action: BreakAction
    channel: Literal["web", "discord", "cubic", "system"] = "web"


class BreakTriggerRequest(BaseModel):
    """Manual break trigger for immediate preview on VirtualCubic/HoloCubic."""

    break_type: BreakType = "micro"
