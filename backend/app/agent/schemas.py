"""Pydantic v2 schemas for Agent conversations, SSE chat, personas, and memory."""

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.agent.tool_receipts import ToolReceipt


class AttachmentSummary(BaseModel):
    """Metadata summary for an uploaded image or PDF attachment."""

    id: int
    conversation_id: int | None = None
    message_id: int | None = None
    filename: str
    mime_type: str
    kind: str
    file_category: str = "other"
    file_size: int = 0
    storage_path: str = ""
    batch_group_id: str | None = None
    chunk_index: int | None = None
    chunk_total: int | None = None
    page_range: str | None = None
    extracted_text: str | None = None
    is_pinned: bool = False
    pin_reason: str | None = None
    expires_at: str = ""
    file_deleted_at: str | None = None
    created_at: str = ""
    file_url: str = ""


class AttachmentPatchRequest(BaseModel):
    """Payload for PATCH /api/v1/agent/attachments/{id}."""

    is_pinned: bool | None = None
    pin_reason: str | None = Field(default=None, max_length=200)
    file_category: str | None = None


class AttachmentCleanupResponse(BaseModel):
    """Response payload for POST /api/v1/agent/attachments/cleanup."""

    purged_count: int
    freed_bytes: int


MAX_USER_MESSAGE_CHARS = 50_000


class ChatRequest(BaseModel):
    """Payload for POST /api/v1/agent/chat."""

    message: str = Field(default="")
    conversation_id: int | None = None
    channel: Literal["main", "web", "discord", "cubic"] = "web"
    stream: bool = True
    attachment_ids: list[int] = Field(default_factory=list)
    reply_to_message_id: int | None = None
    reply_to_snippet: str | None = None

    @model_validator(mode="after")
    def _ensure_message_or_attachments(self) -> "ChatRequest":
        if not self.message.strip() and not self.attachment_ids:
            raise ValueError("請輸入訊息內容或附加至少一個檔案。")
        return self


class ToolExecutionCard(BaseModel):
    """Structured tool call and result summary returned in chat responses."""

    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    result: Any = None


class ChatResponse(BaseModel):
    """Non-streaming response model for POST /api/v1/agent/chat (when stream=False)."""

    conversation_id: int
    reply: str
    bubbles: list[str] = Field(default_factory=list)
    assistant_message_id: int | None = None
    steps_used: int
    tool_cards: list[ToolExecutionCard] = Field(default_factory=list)
    tool_receipts: list[ToolReceipt] = Field(default_factory=list)
    transaction_drafts: list[dict[str, Any]] = Field(default_factory=list)
    attachments: list[AttachmentSummary] = Field(default_factory=list)
    avatar_cue: dict[str, Any] | None = None
    sticker: dict[str, Any] | None = None
    persona_id: int | None = None


class MessageItem(BaseModel):
    """Single message inside a conversation thread."""

    id: int
    conversation_id: int
    role: str
    content: str
    tool_calls_json: str | None = None
    created_at: str
    attachments: list[AttachmentSummary] = Field(default_factory=list)
    tool_receipts: list[ToolReceipt] = Field(default_factory=list)
    sticker: dict[str, Any] | None = None


class ConversationSummary(BaseModel):
    """Summary metadata for GET /api/v1/agent/conversations."""

    id: int
    title: str
    channel: str
    persona_id: int | None = None
    persona_name: str | None = None
    is_archived: bool = False
    is_pinned: bool = False
    created_at: str
    updated_at: str


class ConversationPatchRequest(BaseModel):
    """Payload for PATCH /api/v1/agent/conversations/{id}."""

    title: str | None = Field(default=None, min_length=1, max_length=120)
    is_archived: bool | None = None
    is_pinned: bool | None = None


class ConversationDetailResponse(ConversationSummary):
    """Full conversation thread with messages."""

    messages: list[MessageItem] = Field(default_factory=list)


class PersonaResponse(BaseModel):
    """Response model for an Agent persona preset."""

    id: int
    name: str
    content_md: str
    is_active: bool
    avatar_pack_id: str | None = None
    updated_at: str


class PersonaCreateRequest(BaseModel):
    """Payload for POST /api/v1/agent/personas."""

    name: str = Field(..., min_length=1, max_length=80)
    content_md: str = Field(..., min_length=1)
    is_active: bool = True
    avatar_pack_id: str | None = Field(default=None, max_length=120)


class PersonaUpdateRequest(BaseModel):
    """Payload for PUT /api/v1/agent/personas/{id}."""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    content_md: str | None = Field(default=None, min_length=1)
    is_active: bool | None = None
    avatar_pack_id: str | None = Field(default=None, max_length=120)


class OfficialTwinsImportResponse(BaseModel):
    """Result payload for POST /api/v1/agent/personas/presets/official-twins."""

    created: list[PersonaResponse] = Field(default_factory=list)
    skipped: list[str] = Field(default_factory=list)
    personas: list[PersonaResponse] = Field(default_factory=list)


class ProfileFactResponse(BaseModel):
    """Single L1 user profile fact with historical value and M13B provenance metadata."""

    id: int
    category: str
    fact_key: str
    fact_value: str
    previous_value: str | None = None
    source_message_id: int | None = None
    fact_type: str = "fact"
    source: str = "user_explicit"
    confidence: float = 1.0
    status: str = "active"
    evidence_quote: str | None = None
    expires_at: str | None = None
    updated_at: str


class ProfileFactUpsertRequest(BaseModel):
    """Payload for adding or updating an L1 user profile fact."""

    category: str = Field(default="preference", min_length=1, max_length=64)
    fact_key: str = Field(..., min_length=1, max_length=120)
    fact_value: str = Field(..., min_length=1, max_length=500)
    source_message_id: int | None = None


class ProfileFactUpdateRequest(BaseModel):
    """Payload for PATCH /api/v1/agent/memory/profile/{id}."""

    fact_value: str = Field(..., min_length=1, max_length=500)
    category: str | None = Field(default=None, max_length=64)


class MemorySearchHit(BaseModel):
    """Single FTS5, semantic vector, or hybrid RRF search hit across chats and diaries."""

    message_id: int
    conversation_id: int
    role: str
    content: str
    created_at: str
    source_type: Literal["message", "diary"] = "message"
    match_type: Literal["keyword", "semantic", "hybrid"] = "keyword"
    similarity: float | None = None
    persona_name: str | None = None
