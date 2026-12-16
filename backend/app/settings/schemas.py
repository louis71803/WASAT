"""Pydantic v2 schemas for system settings, named LLM providers, and model discovery."""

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
    feature_habits_enabled: bool = Field(default=True, description="Enable habit tracking module")
    feature_proactive_enabled: bool = Field(default=True, description="Enable proactive companion engine")
    feature_reviews_enabled: bool = Field(default=True, description="Enable daily/weekly/monthly reviews")
    feature_diary_enabled: bool = Field(default=True, description="Enable diary and journal notes module")
    chat_bubble_split_enabled: bool = Field(default=True, description="Enable natural multi-bubble chat replies")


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
    feature_habits_enabled: bool | None = None
    feature_proactive_enabled: bool | None = None
    feature_reviews_enabled: bool | None = None
    feature_diary_enabled: bool | None = None
    chat_bubble_split_enabled: bool | None = None


class LLMInlineProbeRequest(BaseModel):
    """Optional inline form values for POST /api/v1/settings/test-llm before saving."""

    provider_id: int | None = None
    provider_mode: Literal["openai_compatible", "litellm"] | None = None
    base_url: str | None = None
    api_key: str | None = None
    model: str | None = None


class ConnectionTestResponse(BaseModel):
    """Result of testing Firefly III or LLM provider connectivity."""

    ok: bool = Field(..., description="Whether connection test succeeded")
    provider: str = Field(..., description="Target provider or service name")
    message: str = Field(..., description="Human-readable status or version info")


class LLMProviderCreate(BaseModel):
    """Payload for creating a named LLM provider profile."""

    name: str = Field(..., min_length=1, max_length=80)
    provider_mode: Literal["openai_compatible", "litellm"] = "openai_compatible"
    base_url: str = Field(default="http://localhost:11434/v1", max_length=255)
    api_key: str = Field(default="", max_length=500)
    default_model: str = Field(default="gpt-4o-mini", max_length=120)
    cached_models: list[str] = Field(default_factory=list)
    is_active: bool = False


class LLMProviderUpdate(BaseModel):
    """Payload for updating a named LLM provider profile."""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    provider_mode: Literal["openai_compatible", "litellm"] | None = None
    base_url: str | None = None
    api_key: str | None = None
    default_model: str | None = None
    cached_models: list[str] | None = None
    is_active: bool | None = None


class LLMProviderResponse(BaseModel):
    """Response model for a named LLM provider profile (with masked api_key)."""

    id: int
    name: str
    provider_mode: Literal["openai_compatible", "litellm"]
    base_url: str
    api_key_masked: str
    default_model: str
    cached_models: list[str] = Field(default_factory=list)
    is_active: bool
    created_at: str
    updated_at: str


class FetchModelsRequest(BaseModel):
    """Payload for POST /api/v1/settings/providers/fetch-models."""

    provider_id: int | None = None
    base_url: str = Field(..., min_length=1)
    api_key: str = ""


class FetchModelsResponse(BaseModel):
    """Response containing discovered model IDs from /v1/models."""

    ok: bool
    models: list[str] = Field(default_factory=list)
    message: str = ""


class ImportLiteLLMYamlRequest(BaseModel):
    """Payload for POST /api/v1/settings/providers/import-litellm-yaml."""

    name: str = Field(default="LiteLLM Proxy", min_length=1, max_length=80)
    base_url: str = Field(default="http://127.0.0.1:4000/v1", min_length=1)
    api_key: str = ""
    yaml_content: str = Field(..., min_length=1)
    activate: bool = True
