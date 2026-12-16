"""Pydantic v2 schemas for the lightweight diary and notes module."""

from pydantic import BaseModel, Field


class DiaryEntryBase(BaseModel):
    """Base fields for a personal diary entry."""

    entry_date: str = Field(..., description="Date formatted as YYYY-MM-DD")
    title: str = Field(default="", max_length=120, description="Diary entry title")
    mood: str = Field(default="neutral", max_length=32, description="Mood tag or emoji identifier")
    content: str = Field(..., min_length=1, description="Markdown content of the diary")
    tags: list[str] = Field(default_factory=list, description="Categorization tags")


class DiaryEntryCreate(DiaryEntryBase):
    """Payload to create a new diary entry."""

    source: str = Field(default="manual", description="'web', 'manual', 'agent', or 'auto_digest'")
    request_feedback: bool = Field(default=False, description="Generate standalone margin feedback after saving")


class DiaryEntryUpdate(BaseModel):
    """Payload to partially update a diary entry."""

    entry_date: str | None = None
    title: str | None = None
    mood: str | None = None
    content: str | None = None
    tags: list[str] | None = None
    request_feedback: bool = False


class DiaryEntryResponse(DiaryEntryBase):
    """Structured response for a single diary entry."""

    id: int
    source: str
    agent_feedback: str | None = None
    feedback_updated_at: str | None = None
    created_at: str
    updated_at: str


class MonthlyDiarySummary(BaseModel):
    """Aggregated monthly statistics and highlights for reports."""

    month: str
    total_entries: int
    mood_counts: dict[str, int]
    top_tags: list[dict[str, int | str]]
    highlights: list[dict[str, str]]
