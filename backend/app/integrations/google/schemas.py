"""Pydantic v2 schemas for Google Calendar & Tasks integration."""

from pydantic import BaseModel, Field


class GoogleConfigUpdate(BaseModel):
    """Payload for PUT /api/v1/integrations/google/config."""

    enabled: bool | None = None
    bidirectional_enabled: bool | None = None
    pull_interval_minutes: int | None = Field(default=None, ge=5, le=60)
    client_id: str | None = None
    client_secret: str | None = None
    sync_calendar: bool | None = None
    sync_tasks: bool | None = None
    calendar_id: str | None = None
    tasklist_id: str | None = None


class GoogleStatusResponse(BaseModel):
    """Masked Google integration configuration and connection status."""

    configured: bool
    connected: bool
    enabled: bool
    bidirectional_enabled: bool = True
    pull_interval_minutes: int = 10
    account_email: str = ""
    sync_calendar: bool = True
    sync_tasks: bool = True
    calendar_id: str = "primary"
    tasklist_id: str = "@default"
    linked_count: int = 0
    last_synced_at: str | None = None
    last_pulled_at: str | None = None
    last_error: str | None = None
    client_id_masked: str = ""
    client_secret_masked: str = ""


class GoogleAuthorizeUrlResponse(BaseModel):
    """Response containing the Google OAuth 2.0 consent screen URL."""

    authorize_url: str
    state: str


class GoogleSyncNowResponse(BaseModel):
    """Summary returned by manual full push/pull sync."""

    synced_events: int = 0
    synced_tasks: int = 0
    pulled_events: int = 0
    pulled_tasks: int = 0
    errors: list[str] = Field(default_factory=list)
