"""Pydantic v2 schemas for system settings and connectivity tests."""

from typing import Literal

from pydantic import BaseModel, Field


class AppSettingsResponse(BaseModel):
    """Response model for GET /api/v1/settings with secrets masked."""

    user_name: str = Field(default="Master", description="Preferred user display name")
    bot_name: str = Field(default="W.A.S.A.T.", description="Assistant display name")
    timezone: str = Field(default="Asia/Taipei", description="IANA timezone string")
    currency: str = Field(default="TWD", description="Default accounting currency code")
    llm_provider_mode: Literal["openai_compatible", "litellm"] = Field(
        default="openai_compatible",
        description="LLM client backend mode",
    )
    llm_base_url: str = Field(
        default="https://api.openai.com/v1",
        description="OpenAI-compatible base URL",
    )
    llm_api_key: str = Field(default="", description="Masked LLM API key")
    llm_model: str = Field(default="gpt-4o-mini", description="Target LLM model identifier")
    firefly_base_url: str = Field(
        default="http://localhost:18080",
        description="Firefly III instance base URL",
    )
    firefly_api_token: str = Field(default="", description="Masked Firefly III PAT")


class AppSettingsUpdate(BaseModel):
    """Payload for PUT /api/v1/settings (all fields optional for partial updates)."""

    user_name: str | None = None
    bot_name: str | None = None
    timezone: str | None = None
    currency: str | None = None
    llm_provider_mode: Literal["openai_compatible", "litellm"] | None = None
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None
    firefly_base_url: str | None = None
    firefly_api_token: str | None = None


class ConnectionTestResponse(BaseModel):
    """Result of testing Firefly III or LLM provider connectivity."""

    ok: bool = Field(..., description="Whether connection test succeeded")
    provider: str = Field(..., description="Target provider or service name")
    message: str = Field(..., description="Human-readable status or version info")
