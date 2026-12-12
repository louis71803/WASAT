"""APScheduler engine wrapper with max_delay_hours expiration protection and reminder scanning."""

import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import aiosqlite
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.config import get_settings
from app.core.database import get_db_connection
from app.core.events import ReminderTriggeredEvent, event_bus

logger = logging.getLogger("scheduler.engine")


def _resolve_tz(tz_name: str) -> ZoneInfo | type[UTC]:
    """Return ZoneInfo for IANA timezone string, falling back to UTC if unavailable."""
    try:
        return ZoneInfo(tz_name.strip())
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        return UTC


def _parse_iso_datetime(dt_str: str, default_tz_name: str = "UTC") -> datetime | None:
    """Parse ISO timestamp into a timezone-aware UTC datetime object."""
    cleaned = dt_str.strip()
    if not cleaned:
        return None
    try:
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            local_tz = _resolve_tz(default_tz_name)
            dt = dt.replace(tzinfo=local_tz)
        return dt.astimezone(UTC)
    except ValueError:
        return None


async def check_and_fire_reminders(db: aiosqlite.Connection | None = None) -> list[int]:
    """Scan schedule_items for pending reminders within the valid max_delay_hours window."""
    now_utc = datetime.now(UTC)
    fired_ids: list[int] = []
    events_to_publish: list[dict[str, Any]] = []

    async def _scan(conn: aiosqlite.Connection) -> None:
        tz_cursor = await conn.execute(
            "SELECT value FROM app_settings WHERE key = 'timezone'"
        )
        tz_row = await tz_cursor.fetchone()
        user_tz = str(tz_row["value"]) if tz_row else get_settings().wasat_timezone

        cursor = await conn.execute(
            """
            SELECT id, kind, title, description, category, remind_at, max_delay_hours
            FROM schedule_items
            WHERE status = 'pending' AND remind_at IS NOT NULL AND notified_at IS NULL
            """
        )
        rows = await cursor.fetchall()
        for row in rows:
            remind_at = _parse_iso_datetime(row["remind_at"], default_tz_name=user_tz)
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
                events_to_publish.append(
                    {
                        "id": row["id"],
                        "kind": row["kind"],
                        "title": row["title"],
                        "description": row["description"] or "",
                        "remind_at": str(row["remind_at"] or ""),
                        "message": row["description"] or row["title"],
                        "category": row["category"],
                    }
                )
                await conn.execute(
                    """
                    UPDATE schedule_items
                    SET notified_at = datetime('now')
                    WHERE id = ?
                    """,
                    (row["id"],),
                )
    if db is not None:
        await _scan(db)
        await db.commit()
    else:
        async with get_db_connection() as conn:
            await _scan(conn)
            await conn.commit()

    for item in events_to_publish:
        await event_bus.publish(
            ReminderTriggeredEvent(
                item_id=item["id"],
                kind=item["kind"],
                title=item["title"],
                description=item["description"],
                remind_at=item["remind_at"],
                message=item["message"],
                category=item["category"],
            )
        )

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
