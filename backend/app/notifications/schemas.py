"""Pydantic v2 schemas for standalone Notification Center and fulfillment statistics."""

from typing import Literal

from pydantic import BaseModel, Field

NotificationSourceType = Literal["proactive", "reminder", "monthly_report", "break", "system"]
NotificationStatus = Literal["pending", "done", "dismissed", "expired"]
NotificationAckChannel = Literal["web", "discord", "cubic", "system"]


class NotificationItem(BaseModel):
    """Single notification record."""

    id: int
    source_type: str
    source_id: int | None = None
    title: str
    message: str
    avatar_mood: str = "happy"
    status: NotificationStatus = "pending"
    ack_channel: str | None = None
    created_at: str
    expires_at: str | None = None
    responded_at: str | None = None


class NotificationListResponse(BaseModel):
    """Response model for GET /api/v1/notifications."""

    items: list[NotificationItem] = Field(default_factory=list)
    pending_count: int = 0


class NotificationAckRequest(BaseModel):
    """Payload for POST /api/v1/notifications/{id}/ack."""

    status: Literal["done", "dismissed"]
    channel: NotificationAckChannel = "web"


class SourceTypeStats(BaseModel):
    """Fulfillment breakdown for a single notification source_type."""

    total: int = 0
    done: int = 0
    dismissed: int = 0
    expired: int = 0
    pending: int = 0
    completion_rate: float = 0.0


class NotificationStatsResponse(BaseModel):
    """Response model for GET /api/v1/notifications/stats."""

    days: int = 30
    total: int = 0
    done: int = 0
    dismissed: int = 0
    expired: int = 0
    pending: int = 0
    completion_rate: float = 0.0
    by_source_type: dict[str, SourceTypeStats] = Field(default_factory=dict)
