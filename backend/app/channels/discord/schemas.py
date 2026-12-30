"""Pydantic v2 schemas for Discord Bot configuration, runtime status, and test notifications."""

from pydantic import BaseModel, Field


class DiscordConfigMasked(BaseModel):
    """Masked Discord channel configuration safe for API responses."""

    enabled: bool = False
    bot_token: str = ""
    has_bot_token: bool = False
    allowed_user_id: str = ""
    notify_channel_id: str = ""
    chat_channel_id: str = ""
    debounce_ms: int = 2500
    react_only_enabled: bool = True


class DiscordConfigUpdate(BaseModel):
    """Payload for PUT /api/v1/channels/discord/config."""

    enabled: bool | None = None
    bot_token: str | None = Field(default=None, max_length=256)
    allowed_user_id: str | None = Field(default=None, max_length=256)
    notify_channel_id: str | None = Field(default=None, max_length=64)
    chat_channel_id: str | None = Field(default=None, max_length=64)
    debounce_ms: int | None = Field(default=None, ge=0, le=6000)
    react_only_enabled: bool | None = None


class DiscordStatusResponse(BaseModel):
    """Response model for GET /api/v1/channels/discord/status and lifecycle endpoints."""

    installed: bool
    enabled: bool
    running: bool
    bot_user: str | None = None
    guild_count: int = 0
    last_error: str | None = None
    config: DiscordConfigMasked


class TestNotifyResponse(BaseModel):
    """Response model for POST /api/v1/channels/discord/test-notify."""

    ok: bool
    message: str
    target: str = ""
