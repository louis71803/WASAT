"""Pydantic v2 schemas for optional L2 semantic vector memory APIs."""

from typing import Literal

from pydantic import BaseModel, Field


class SemanticMemoryConfigUpdate(BaseModel):
    """Payload for PUT /api/v1/agent/memory/semantic/config."""

    enabled: bool | None = None
    auto_recall_enabled: bool | None = None
    auto_recall_top_k: int | None = Field(default=None, ge=1, le=5)
    auto_recall_min_score: float | None = Field(default=None, ge=0.30, le=0.90)
    source_mode: Literal["provider", "custom"] | None = None
    provider_id: int | None = None
    embedding_model: str | None = None
    custom_base_url: str | None = None
    custom_api_key: str | None = None


class SemanticMemoryStatusResponse(BaseModel):
    """Response model for GET /status and PUT /config."""

    enabled: bool
    auto_recall_enabled: bool
    auto_recall_top_k: int
    auto_recall_min_score: float
    source_mode: Literal["provider", "custom"]
    provider_id: int | None = None
    embedding_model: str
    custom_base_url: str
    custom_api_key_masked: str
    vector_engine: Literal["sqlite-vec", "python-cosine"]
    sqlite_vec_available: bool
    indexed_messages: int
    indexed_diaries: int
    mismatched_count: int
    last_indexed_at: str | None = None
    last_error: str | None = None


class SemanticTestRequest(BaseModel):
    """Optional inline form overrides for POST /api/v1/agent/memory/semantic/test."""

    source_mode: Literal["provider", "custom"] | None = None
    provider_id: int | None = None
    embedding_model: str | None = None
    custom_base_url: str | None = None
    custom_api_key: str | None = None


class SemanticTestResponse(BaseModel):
    """Result of probing the configured /embeddings endpoint."""

    ok: bool
    dimensions: int | None = None
    latency_ms: int = 0
    message: str


class SemanticReindexRequest(BaseModel):
    """Payload for POST /api/v1/agent/memory/semantic/reindex."""

    full_rebuild: bool = False


class SemanticReindexResponse(BaseModel):
    """Summary counters for batch indexing / full rebuild."""

    indexed_messages: int
    indexed_diaries: int
    skipped: int
    errors: list[str] = Field(default_factory=list)


class SemanticClearResponse(BaseModel):
    """Response for DELETE /api/v1/agent/memory/semantic/index."""

    deleted: int
