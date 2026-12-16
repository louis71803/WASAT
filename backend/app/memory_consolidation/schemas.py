"""Pydantic v2 schemas for L4 memory consolidation status, runs, and memory overview."""

from typing import Literal

from pydantic import BaseModel, Field


class ConsolidationStatusResponse(BaseModel):
    """Current status and backlog metrics for the L4 dreaming pipeline."""

    enabled: bool = True
    running: bool = False
    last_run_at: str | None = None
    watermark_message_id: int = 0
    pending_messages: int = 0
    pending_signals: int = 0
    cooldown_hours: int = 4
    min_new_messages: int = 15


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


class RelationshipPolicyItem(BaseModel):
    """Layer-5 companion interaction policy ('how to treat the user')."""

    id: int
    policy_key: str
    category: str = "style"
    instruction: str
    source: str = "auto_inferred"
    confidence: float = 0.7
    active: bool = True
    updated_at: str


class MemoryOverviewResponse(BaseModel):
    """Combined Layer-3 brief, Layer-4 people, and Layer-5 policies overview."""

    latest_brief: MemoryBriefItem | None = None
    people: list[PersonEntityItem] = Field(default_factory=list)
    policies: list[RelationshipPolicyItem] = Field(default_factory=list)
