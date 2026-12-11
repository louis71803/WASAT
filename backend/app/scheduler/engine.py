"""APScheduler engine wrapper with max_delay_hours expiration protection and reminder scanning."""

import logging
from datetime import UTC, datetime, timedelta

import aiosqlite
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.database import get_db_connection
from app.core.events import ReminderTriggeredEvent, event_bus

logger = logging.getLogger("scheduler.engine")


def _parse_iso_datetime(dt_str: str) -> datetime | None:
    """Parse ISO formatted timestamp string into UTC datetime object."""
    cleaned = dt_str.strip()
    if not cleaned:
        return None
    try:
        # Support format YYYY-MM-DDTHH:MM:SS or with offset/Z
        dt = datetime.fromisoformat(cleaned)
        return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    except ValueError:
        return None


async def check_and_fire_reminders(db: aiosqlite.Connection | None = None) -> list[int]:
    """Scan schedule_items for pending reminders within the valid max_delay_hours window."""
    now_utc = datetime.now(UTC)
    fired_ids: list[int] = []

    async def _scan(conn: aiosqlite.Connection) -> None:
        cursor = await conn.execute(
            """
            SELECT id, kind, title, description, category, remind_at, max_delay_hours
            FROM schedule_items
            WHERE status = 'pending' AND remind_at IS NOT NULL AND notified_at IS NULL
            """
        )
        rows = await cursor.fetchall()
        for row in rows:
            remind_at = _parse_iso_datetime(row["remind_at"])
            if not remind_at:
                continue

            max_delay = timedelta(hours=int(row["max_delay_hours"]))
            # If current time is past remind_at
            if now_utc >= remind_at:
                # Late check: past window => mark as expired/cancelled to avoid spamming after reboot
                if now_utc - remind_at > max_delay:
                    await conn.execute(
                        "UPDATE schedule_items SET status = 'cancelled' WHERE id = ?",
                        (row["id"],),
                    )
                    continue

                # Valid trigger window => fire event and update notified_at
                fired_ids.append(row["id"])
                await conn.execute(
                    """
                    UPDATE schedule_items
                    SET notified_at = datetime('now')
                    WHERE id = ?
                    """,
                    (row["id"],),
                )
                await event_bus.publish(
                    ReminderTriggeredEvent(
                        item_id=row["id"],
                        kind=row["kind"],
                        title=row["title"],
                        message=row["description"] or row["title"],
                        category=row["category"],
                    )
                )
        await conn.commit()

    if db is not None:
        await _scan(db)
    else:
        async with get_db_connection() as conn:
            await _scan(conn)

    return fired_ids


class SchedulerEngine:
    """Manages APScheduler lifecycle and periodic jobs."""

    def __init__(self) -> None:
        self.scheduler = AsyncIOScheduler()
        self._running = False

    def start(self) -> None:
        """Start background scheduler if not already running."""
        if not self._running:
            self.scheduler.add_job(
                check_and_fire_reminders,
                "interval",
                seconds=10,
                id="reminder_scanner",
                replace_existing=True,
            )
            self.scheduler.start()
            self._running = True

    def stop(self) -> None:
        """Shut down the background scheduler."""
        if self._running:
            try:
                self.scheduler.shutdown(wait=False)
            except (RuntimeError, OSError) as exc:
                logger.warning("Error during scheduler shutdown: %s", exc)
            self._running = False


scheduler_engine = SchedulerEngine()
