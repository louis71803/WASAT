"""EventBus sync hooks for notifications/ (strictly depends only on core/)."""

from datetime import UTC, datetime

from app.core.database import get_db_connection
from app.core.events import (
    EventBus,
    NotificationAckedEvent,
    ScheduleChangedEvent,
    ScheduleDeletedEvent,
    event_bus,
)


def _utc_now_str() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


async def _ack_pending_reminders(
    target_bus: EventBus,
    item_id: int,
    ack_status: str,
) -> None:
    """Mark all pending reminder notifications for item_id as ack_status and publish ack events."""
    now_str = _utc_now_str()
    acked_ids: list[int] = []
    async with get_db_connection() as db:
        cur = await db.execute(
            """
            SELECT id FROM notifications
            WHERE status = 'pending' AND source_type = 'reminder' AND source_id = ?
            """,
            (item_id,),
        )
        rows = await cur.fetchall()
        if not rows:
            return
        for row in rows:
            nid = int(row["id"])
            upd = await db.execute(
                """
                UPDATE notifications
                SET status = ?, ack_channel = 'web', responded_at = ?
                WHERE id = ? AND status = 'pending'
                """,
                (ack_status, now_str, nid),
            )
            if upd.rowcount and upd.rowcount > 0:
                acked_ids.append(nid)
        await db.commit()
    for nid in acked_ids:
        await target_bus.publish(
            NotificationAckedEvent(
                notification_id=nid,
                status=ack_status,
                channel="web",
                source_type="reminder",
                source_id=item_id,
            )
        )


def bind_notification_schedule_sync(bus: EventBus | None = None) -> None:
    """Subscribe to ScheduleChangedEvent & ScheduleDeletedEvent to clear stale reminder badges."""
    target_bus = bus or event_bus

    async def _on_schedule_changed(event: ScheduleChangedEvent) -> None:
        if event.status == "done" and event.kind in ("todo", "reminder"):
            await _ack_pending_reminders(target_bus, event.item_id, "done")
            return
        if event.status == "cancelled":
            await _ack_pending_reminders(target_bus, event.item_id, "dismissed")
            return
        if event.status == "pending" and event.remind_rescheduled:
            await _ack_pending_reminders(target_bus, event.item_id, "dismissed")

    async def _on_schedule_deleted(event: ScheduleDeletedEvent) -> None:
        await _ack_pending_reminders(target_bus, event.item_id, "dismissed")

    target_bus.subscribe(ScheduleChangedEvent, _on_schedule_changed)
    target_bus.subscribe(ScheduleDeletedEvent, _on_schedule_deleted)
