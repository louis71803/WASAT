"""Pydantic v2 schemas for M14B Decision Gates (Gate 1/2/3), config, and sanitized traces."""

from typing import Literal

from pydantic import BaseModel, Field

from app.llm.decision_client import DecisionApiProtocol, EffectiveDecisionProtocol

ToolDomain = Literal[
    "finance",
    "schedule",
    "habit",
    "attachment",
    "forget",
    "diary",
    "profile",
    "notification",
    "memory_search",
    "web_search",
    "goal",
]

ALL_TOOL_DOMAINS: tuple[str, ...] = (
    "finance",
    "schedule",
    "habit",
    "attachment",
    "forget",
    "diary",
    "profile",
    "notification",
    "memory_search",
    "web_search",
    "goal",
)

MoodEnergy = Literal["playful", "neutral", "tired_low", "stressed"]

VALID_FILE_CATEGORIES: frozenset[str] = frozenset({
    "receipt_invoice",
    "schedule_poster",
    "document_study",
    "screenshot_ui",
    "personal_photo",
    "meme_sticker",
    "other",
})


class TurnDecision(BaseModel):
    """Gate 1 structured decision for tool domains, auto-recall, mood, and file categories."""

    tool_domains: list[str] = Field(default_factory=list)
    needs_memory_recall: bool = True
    user_mood_energy: MoodEnergy = "neutral"
    tone_hint: str = ""
    target_file_categories: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    used_fallback: bool = False
    latency_ms: int = 0


class ForgetConsentVerdict(BaseModel):
    """Gate 2 independent confirmation verdict for irreversible safe memory forgetting."""

    is_unambiguous_consent: bool = False
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    reason: str = ""
    used_fallback: bool = False
    latency_ms: int = 0


class DeskScheduleVerdict(BaseModel):
    """Gate 3 semantic verdict on whether an unknown schedule title is desk-work compatible."""

    is_desk_work: bool = False
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    reason: str = ""
    used_fallback: bool = False
    latency_ms: int = 0


class DecisionConfigResponse(BaseModel):
    """Runtime status, API protocol, and per-gate toggles for the optional Decision role."""

    role_configured: bool
    effective_model: str
    api_protocol: DecisionApiProtocol = "auto"
    effective_protocol: EffectiveDecisionProtocol = "chat_json"
    turn_router_enabled: bool = True
    forget_gate_enabled: bool = True
    schedule_guard_enabled: bool = True
    avatar_director_enabled: bool = True


class DecisionConfigUpdate(BaseModel):
    """Partial update payload for toggling individual M14B/M15C Decision gates and API protocol."""

    api_protocol: DecisionApiProtocol | None = None
    turn_router_enabled: bool | None = None
    forget_gate_enabled: bool | None = None
    schedule_guard_enabled: bool | None = None
    avatar_director_enabled: bool | None = None


class DecisionTraceItem(BaseModel):
    """Sanitized in-memory diagnostic trace entry (never stores raw sensitive user chats)."""

    gate: Literal["turn_router", "forget_gate", "schedule_guard", "avatar_director", "discord_react_only"]
    latency_ms: int
    summary: str
    fallback: bool
    created_at: str
