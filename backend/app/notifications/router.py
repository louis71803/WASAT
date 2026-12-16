"""FastAPI router for /api/v1/notifications/* standalone Notification Center."""

from typing import Annotated, Literal

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.database import get_db
from app.notifications.schemas import (
    NotificationAckRequest,
    NotificationItem,
    NotificationListResponse,
    NotificationStatsResponse,
)
from app.notifications.service import (
    acknowledge_notification,
    get_notification_stats,
    list_notifications,
)

router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.get("", response_model=NotificationListResponse)
async def read_notifications(
    db: DbConn,
    status: Annotated[
        Literal["all", "pending", "done", "dismissed", "expired"],
        Query(),
    ] = "all",
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> NotificationListResponse:
    """List notifications filtered by status with current pending_count."""
    return await list_notifications(db, status=status, limit=limit)


@router.get("/stats", response_model=NotificationStatsResponse)
async def read_notification_stats(
    db: DbConn,
    days: Annotated[int, Query(ge=1, le=365)] = 30,
) -> NotificationStatsResponse:
    """Get fulfillment statistics and completion_rate for the last N days."""
    return await get_notification_stats(db, days=days)


@router.post("/{notification_id}/ack", response_model=NotificationItem)
async def ack_notification_endpoint(
    notification_id: int,
    payload: NotificationAckRequest,
    db: DbConn,
) -> NotificationItem:
    """Mark a notification done or dismissed and broadcast NotificationAckedEvent."""
    updated = await acknowledge_notification(
        db,
        notification_id=notification_id,
        status=payload.status,
        channel=payload.channel,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Notification not found")
    return updated
