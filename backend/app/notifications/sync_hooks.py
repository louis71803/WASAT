"""EventBus sync hooks for notifications/ (strictly depends only on core/)."""

from datetime import UTC, datetime

from app.core.database import get_db_connection
from app.core.events import (
    EventBus,
    NotificationAckedEvent,
    ScheduleChangedEvent,
    event_bus,
)


def _utc_now_str() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def bind_notification_schedule_sync(bus: EventBus | None = None) -> None:
    """Subscribe to ScheduleChangedEvent to auto-ack matching pending reminder notifications."""
    target_bus = bus or event_bus

    async def _on_schedule_changed(event: ScheduleChangedEvent) -> None:
        if event.status != "done" or event.kind not in ("todo", "reminder"):
            return
        now_str = _utc_now_str()
        acked_ids: list[int] = []
        async with get_db_connection() as db:
            cur = await db.execute(
                """
                SELECT id FROM notifications
                WHERE status = 'pending' AND source_type = 'reminder' AND source_id = ?
                """,
                (event.item_id,),
            )
            rows = await cur.fetchall()
            if not rows:
                return
            for row in rows:
                nid = int(row["id"])
                upd = await db.execute(
                    """
                    UPDATE notifications
                    SET status = 'done', ack_channel = 'web', responded_at = ?
                    WHERE id = ? AND status = 'pending'
                    """,
                    (now_str, nid),
                )
                if upd.rowcount and upd.rowcount > 0:
                    acked_ids.append(nid)
            await db.commit()
        for nid in acked_ids:
            await target_bus.publish(
                NotificationAckedEvent(
                    notification_id=nid,
                    status="done",
                    channel="web",
                    source_type="reminder",
                    source_id=event.item_id,
                )
            )

    target_bus.subscribe(ScheduleChangedEvent, _on_schedule_changed)
