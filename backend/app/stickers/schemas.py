"""Pydantic v2 schemas for adaptive sticker/meme catalog, config, and message payloads."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

StickerFrequencyMode = Literal["adaptive", "low", "lively", "on_demand", "off"]
StickerOnlineProvider = Literal["none", "giphy", "klipy"]
StickerContentFilter = Literal["off", "medium", "strict"]
StickerSource = Literal["collected", "custom", "official", "online_gif"]

VALID_FREQUENCY_MODES: frozenset[str] = frozenset({"adaptive", "low", "lively", "on_demand", "off"})
VALID_ONLINE_PROVIDERS: frozenset[str] = frozenset({"none", "giphy", "klipy"})
VALID_CONTENT_FILTERS: frozenset[str] = frozenset({"off", "medium", "strict"})


class StickerConfigResponse(BaseModel):
    """Public configuration response for GET/PUT /api/v1/stickers/config."""

    enabled: bool = True
    frequency_mode: StickerFrequencyMode = "adaptive"
    auto_collect_enabled: bool = True
    user_ema: float = 0.05
    turns_since_last: int = 99
    effective_tier: str = "極低頻"
    online_provider: StickerOnlineProvider = "none"
    online_api_key_masked: str = ""
    has_online_api_key: bool = False
    online_content_filter: StickerContentFilter = "medium"
    last_online_error: str | None = None


class StickerOnlineTestRequest(BaseModel):
    """Optional request payload for POST /api/v1/stickers/test-online."""

    provider: StickerOnlineProvider | None = None
    api_key: str | None = None
    content_filter: StickerContentFilter | None = None
    query: str = "cat laugh"


class StickerOnlineTestResponse(BaseModel):
    """Diagnostic response for POST /api/v1/stickers/test-online."""

    ok: bool
    provider: str
    latency_ms: int = 0
    sample_url: str | None = None
    sample_title: str = ""
    message: str = ""


class StickerConfigUpdate(BaseModel):
    """Partial update payload for PUT /api/v1/stickers/config."""

    enabled: bool | None = None
    frequency_mode: StickerFrequencyMode | None = None
    auto_collect_enabled: bool | None = None
    online_provider: StickerOnlineProvider | None = None
    online_api_key: str | None = None
    online_content_filter: StickerContentFilter | None = None


class StickerAssetItem(BaseModel):
    """Single stored sticker/meme asset item."""

    id: int
    source: Literal["collected", "custom", "official"]
    filename: str
    mime_type: str
    storage_path: str
    url: str
    tags: list[str] = Field(default_factory=list)
    moods: list[str] = Field(default_factory=list)
    origin_attachment_id: int | None = None
    use_count: int = 0
    last_used_at: str | None = None
    enabled: bool = True
    created_at: str = ""


class StickerListResponse(BaseModel):
    """Response payload for GET /api/v1/stickers."""

    stickers: list[StickerAssetItem] = Field(default_factory=list)
    ema: float = 0.05
    turns_since_last: int = 99
    effective_tier: str = "極低頻"


class StickerPatchRequest(BaseModel):
    """Partial edit payload for PATCH /api/v1/stickers/{id}."""

    tags: list[str] | None = None
    moods: list[str] | None = None
    enabled: bool | None = None


class StickerPayload(BaseModel):
    """Compact reply sticker payload attached to an assistant message (Web & Discord)."""

    sticker_id: int | None = None
    source: str
    title: str = ""
    url: str
    mime_type: str = "image/webp"
    local_path: str | None = None
