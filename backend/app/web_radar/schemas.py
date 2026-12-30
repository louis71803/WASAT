"""Pydantic v2 schemas for W.A.S.A.T. Web Radar search engine & configuration."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

WebSearchProvider = Literal["rss_only", "tavily", "brave", "searxng"]


class WebSearchResult(BaseModel):
    """Unified sanitized search result item across Lv.0 RSS, Lv.1 Tavily/Brave, and Lv.2 SearXNG."""

    title: str
    url: str
    snippet: str = ""
    source: str = ""
    published_at: str = ""


class WebRadarConfigResponse(BaseModel):
    """Safe API response for Web Radar settings (API key is always masked)."""

    enabled: bool = False
    provider: WebSearchProvider = "rss_only"
    api_key_masked: str = ""
    has_api_key: bool = False
    searxng_url: str = ""
    custom_rss_urls: list[str] = Field(default_factory=list)
    firewall_blocked_count: int = 0
    proactive_share_enabled: bool = False
    weekly_share_cap: int = 3


class WebRadarConfigUpdate(BaseModel):
    """Partial update payload for Web Radar settings."""

    enabled: bool | None = None
    provider: WebSearchProvider | None = None
    api_key: str | None = None
    searxng_url: str | None = None
    custom_rss_urls: list[str] | None = None
    proactive_share_enabled: bool | None = None
    weekly_share_cap: int | None = Field(default=None, ge=0, le=50)


class InterestSeedResponse(BaseModel):
    """Public interest seed item exposed to the Settings management UI."""

    id: int
    topic: str
    affinity_score: float
    mention_count: int
    source_hint: str = ""
    ready_after: str
    cooldown_until: str | None = None
    source: Literal["auto_inferred", "user_explicit"] = "auto_inferred"
    muted: bool = False
    created_at: str
    updated_at: str


class InterestSeedCreateRequest(BaseModel):
    """Manual creation payload for a user-explicit public interest topic."""

    topic: str = Field(..., min_length=2, max_length=12)
    source_hint: str = Field(default="", max_length=120)


class InterestSeedUpdateRequest(BaseModel):
    """Partial update payload for muting, score tuning, or clearing cooldown."""

    muted: bool | None = None
    affinity_score: float | None = Field(default=None, ge=0.0, le=10.0)
    clear_cooldown: bool = False


class SharedTopicResponse(BaseModel):
    """Recent shared topic entry with settled feedback state."""

    id: int
    url: str
    title: str
    topic: str
    persona_id: int | None = None
    notification_id: int | None = None
    message_id: int | None = None
    feedback_score: int = 0
    feedback_settled: bool = False
    shared_at: str


class InterestSeedsOverviewResponse(BaseModel):
    """Combined payload for GET /api/v1/web-radar/interests."""

    seeds: list[InterestSeedResponse] = Field(default_factory=list)
    recent_shares: list[SharedTopicResponse] = Field(default_factory=list)
    shares_last_7_days: int = 0
    weekly_share_cap: int = 3


class WebRadarTestRequest(BaseModel):
    """Optional unsaved form overrides when testing Web Radar connectivity."""

    provider: WebSearchProvider | None = None
    api_key: str | None = None
    searxng_url: str | None = None
    custom_rss_urls: list[str] | None = None
    query: str | None = None


class WebRadarTestResponse(BaseModel):
    """Connectivity & search probe response for Settings UI."""

    ok: bool
    provider: WebSearchProvider
    result_count: int = 0
    latency_ms: int = 0
    sample_title: str = ""
    message: str = ""
