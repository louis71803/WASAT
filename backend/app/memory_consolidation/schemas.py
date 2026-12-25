"""Pydantic v2 schemas for L4 memory consolidation, entity CRUD, Markdown export, and safe forget."""

from typing import Literal

from pydantic import BaseModel, Field


class ConsolidationStatusResponse(BaseModel):
    """Current status and backlog metrics for the L4 dreaming pipeline."""

    enabled: bool = True
    auto_digest_enabled: bool = False
    running: bool = False
    last_run_at: str | None = None
    watermark_message_id: int = 0
    pending_messages: int = 0
    pending_signals: int = 0
    pending_diaries: int = 0
    cooldown_hours: int = 4
    min_new_messages: int = 15


class ConsolidationConfigUpdate(BaseModel):
    """Runtime toggles for L4 dreaming and optional daily auto-digest."""

    enabled: bool | None = None
    auto_digest_enabled: bool | None = None


class ConsolidationCleanupRequest(BaseModel):
    """Options for one-click safe memory deduplication and cleanup."""

    remove_paused_auto_policies: bool = True
    remove_auto_digests: bool = False
    semantic_dedupe_with_llm: bool = True
    persona_id: int | None = None


class ConsolidationCleanupResponse(BaseModel):
    """Summary counts from safe memory deduplication and cleanup."""

    paused_policies_deleted: int = 0
    auto_digests_deleted: int = 0
    facts_superseded: int = 0
    policies_deduped: int = 0
    llm_used: bool = False
    note: str = ""


class ConsolidationRunResponse(BaseModel):
    """Structured outcome of a single L4 consolidation run."""

    status: Literal["completed", "skipped", "error"]
    reason: str = ""
    digest_created: bool = False
    facts_upserted: int = 0
    people_upserted: int = 0
    policies_upserted: int = 0
    brief_updated: bool = False
    signals_processed: int = 0
    new_watermark_message_id: int = 0


class MemoryBriefItem(BaseModel):
    """Latest rolling Layer-3 life context brief."""

    id: int
    brief_md: str
    watermark_message_id: int
    signals_processed: int
    created_at: str


class PersonEntityItem(BaseModel):
    """Layer-4 known person & relationship profile."""

    id: int
    name: str
    aliases: list[str] = Field(default_factory=list)
    relationship: str = ""
    summary: str = ""
    notes: str = ""
    source: str = "auto_inferred"
    updated_at: str


class PersonCreateRequest(BaseModel):
    """Manual creation payload for a Layer-4 person entity (forced user_explicit)."""

    name: str = Field(min_length=1, max_length=80)
    aliases: list[str] = Field(default_factory=list)
    relationship: str = Field(default="", max_length=80)
    summary: str = Field(default="", max_length=300)
    notes: str = Field(default="", max_length=500)


class PersonUpdateRequest(BaseModel):
    """Manual partial update payload for a Layer-4 person entity (forced user_explicit)."""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    aliases: list[str] | None = None
    relationship: str | None = Field(default=None, max_length=80)
    summary: str | None = Field(default=None, max_length=300)
    notes: str | None = Field(default=None, max_length=500)


class RelationshipPolicyItem(BaseModel):
    """Layer-5 companion interaction policy ('how to treat the user'), scoped per persona."""

    id: int
    persona_id: int = 1
    policy_key: str
    category: str = "style"
    instruction: str
    source: str = "auto_inferred"
    confidence: float = 0.7
    active: bool = True
    updated_at: str


class PolicyCreateRequest(BaseModel):
    """Manual creation payload for a Layer-5 relationship policy (forced user_explicit)."""

    policy_key: str = Field(min_length=1, max_length=80)
    category: Literal["banter", "warmth", "style", "boundary"] = "style"
    instruction: str = Field(min_length=1, max_length=300)
    active: bool = True
    persona_id: int | None = None


class PolicyUpdateRequest(BaseModel):
    """Manual partial update payload for a Layer-5 relationship policy (forced user_explicit)."""

    category: Literal["banter", "warmth", "style", "boundary"] | None = None
    instruction: str | None = Field(default=None, min_length=1, max_length=300)
    active: bool | None = None


class MemoryOverviewResponse(BaseModel):
    """Combined Layer-3 brief, Layer-4 people, and persona-scoped Layer-5 policies overview."""

    latest_brief: MemoryBriefItem | None = None
    people: list[PersonEntityItem] = Field(default_factory=list)
    policies: list[RelationshipPolicyItem] = Field(default_factory=list)
    persona_id: int | None = None
    persona_name: str | None = None


class MemoryExportResponse(BaseModel):
    """Structured Markdown backup export payload (strictly excluding forgotten plaintext)."""

    filename: str
    markdown: str


class ForgetPlanRequest(BaseModel):
    """Stage 1 read-only forget scan request."""

    topic: str = Field(min_length=1, max_length=200)
    keywords: list[str] = Field(default_factory=list)


class ForgetPlanCounts(BaseModel):
    """Per-table target counts and uncleanable counts from Stage 1 scan."""

    facts: int = 0
    people: int = 0
    policies: int = 0
    embeddings: int = 0
    briefs: int = 0
    uncleanable_messages: int = 0
    uncleanable_diaries: int = 0


class ForgetPlanResponse(BaseModel):
    """Stage 1 read-only inventory report returned before explicit user confirmation."""

    plan_token: str
    status: str
    expires_at: str
    scope_summary: str
    counts: ForgetPlanCounts
    irreversible_notice: str
    cannot_clean_notice: str
    writeback_tasks_notice: str
    confirmation_rule: str


class ForgetExecuteRequest(BaseModel):
    """Stage 2 forget execution payload requiring explicit confirmation."""

    plan_token: str = Field(min_length=1, max_length=64)
    confirmed: bool = False


class ForgetDeletedCounts(BaseModel):
    """Deleted row counts per cleaned table."""

    facts: int = 0
    people: int = 0
    policies: int = 0
    embeddings: int = 0
    briefs: int = 0


class ForgetExecuteResponse(BaseModel):
    """Stage 2 execution result with honest verification status."""

    plan_token: str
    status: str
    cleaned_verified: bool
    tombstone_written: bool
    deleted_counts: ForgetDeletedCounts
    message: str


class TombstoneItem(BaseModel):
    """Sanitized forgotten tombstone entry (zero plaintext)."""

    id: int
    scope_summary: str
    created_at: str


class TombstonesListResponse(BaseModel):
    """List of active irreversible hash tombstones."""

    total: int
    items: list[TombstoneItem] = Field(default_factory=list)
