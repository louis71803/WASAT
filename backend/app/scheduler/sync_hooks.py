"""EventBus sync hooks for scheduler/ (strictly depends only on core/ and scheduler/)."""

from app.core.database import get_db_connection
from app.core.events import EventBus, NotificationAckedEvent, event_bus
from app.scheduler.schemas import ScheduleItemUpdate
from app.scheduler.service import get_schedule_item, update_schedule_item


def bind_scheduler_notification_sync(bus: EventBus | None = None) -> None:
    """Subscribe to NotificationAckedEvent to mark matching pending schedules as done."""
    target_bus = bus or event_bus

    async def _on_notification_acked(event: NotificationAckedEvent) -> None:
        if event.status != "done" or event.source_type != "reminder" or event.source_id is None:
            return
        async with get_db_connection() as db:
            item = await get_schedule_item(db, event.source_id)
            if item is None or item.status != "pending":
                return
            await update_schedule_item(
                db,
                event.source_id,
                ScheduleItemUpdate(status="done"),
                emit_event=True,
            )

    target_bus.subscribe(NotificationAckedEvent, _on_notification_acked)
