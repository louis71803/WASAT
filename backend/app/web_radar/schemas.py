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


class WebRadarConfigUpdate(BaseModel):
    """Partial update payload for Web Radar settings."""

    enabled: bool | None = None
    provider: WebSearchProvider | None = None
    api_key: str | None = None
    searxng_url: str | None = None
    custom_rss_urls: list[str] | None = None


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
