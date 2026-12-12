"""EventBus subscriber handlers for Google Calendar & Tasks one-way push sync."""

import logging
import sqlite3

import aiosqlite
import httpx

from app.core.config import get_settings
from app.core.database import get_db_connection
from app.core.events import (
    HabitChangedEvent,
    HabitDeletedEvent,
    ScheduleChangedEvent,
    ScheduleDeletedEvent,
)
from app.habits.service import get_habit
from app.integrations.google.calendar_client import delete_event
from app.integrations.google.oauth_base import (
    get_google_runtime_config,
    upsert_google_setting,
)
from app.integrations.google.tasks_client import delete_task
from app.integrations.google.token_refresh import get_valid_access_token
from app.scheduler.service import get_schedule_item

logger = logging.getLogger("integrations.google.handlers")


async def get_timezone(db: aiosqlite.Connection) -> str:
    """Read user timezone from app_settings."""
    cur = await db.execute("SELECT value FROM app_settings WHERE key = 'timezone'")
    row = await cur.fetchone()
    return (str(row["value"]).strip() if row else "") or get_settings().wasat_timezone


async def find_sync_link(
    db: aiosqlite.Connection,
    entity_type: str,
    local_item_id: int,
    provider: str,
) -> str | None:
    """Find existing external_id in external_sync_links."""
    cur = await db.execute(
        """
        SELECT external_id FROM external_sync_links
        WHERE entity_type = ? AND local_item_id = ? AND provider = ?
        """,
        (entity_type, local_item_id, provider),
    )
    row = await cur.fetchone()
    return str(row["external_id"]) if row else None


async def remove_sync_link(
    db: aiosqlite.Connection,
    entity_type: str,
    local_item_id: int,
    provider: str,
) -> None:
    """Delete entry from external_sync_links."""
    await db.execute(
        """
        DELETE FROM external_sync_links
        WHERE entity_type = ? AND local_item_id = ? AND provider = ?
        """,
        (entity_type, local_item_id, provider),
    )
    await db.commit()


async def record_sync_error(db: aiosqlite.Connection, msg: str) -> None:
    """Log and persist error message into google_last_error."""
    logger.warning("Google sync warning: %s", msg)
    await upsert_google_setting(db, "google_last_error", msg[:300])
    await db.commit()


async def handle_schedule_changed(event: ScheduleChangedEvent) -> None:
    """EventBus subscriber: open isolated DB connection and push schedule/todo/reminder change."""
    try:
        async with get_db_connection() as db:
            cfg = await get_google_runtime_config(db)
            if not cfg.enabled:
                return
            token = await get_valid_access_token(db)
            if not token:
                return
            item = await get_schedule_item(db, event.item_id)
            if not item:
                return
            tz_str = await get_timezone(db)
            try:
                from app.integrations.google.sync_service import (
                    sync_single_schedule_item,
                )
                await sync_single_schedule_item(db, item, cfg, token, tz_str)
            except (httpx.HTTPError, RuntimeError, ValueError) as exc:
                await record_sync_error(db, str(exc))
    except (sqlite3.Error, OSError) as exc:
        logger.warning("DB error in handle_schedule_changed: %s", exc)


async def handle_schedule_deleted(event: ScheduleDeletedEvent) -> None:
    """EventBus subscriber: open isolated DB connection and delete remote Calendar Event or Task."""
    try:
        async with get_db_connection() as db:
            cfg = await get_google_runtime_config(db)
            if not cfg.enabled:
                return
            token = await get_valid_access_token(db)
            if not token:
                return
            provider = "google_calendar" if event.kind == "schedule" else "google_tasks"
            ext_id = await find_sync_link(db, "schedule_item", event.item_id, provider)
            if not ext_id:
                return
            try:
                if provider == "google_calendar" and cfg.sync_calendar:
                    await delete_event(token, cfg.calendar_id, ext_id)
                elif provider == "google_tasks" and cfg.sync_tasks:
                    await delete_task(token, cfg.tasklist_id, ext_id)
                await remove_sync_link(db, "schedule_item", event.item_id, provider)
            except (httpx.HTTPError, RuntimeError, ValueError) as exc:
                await record_sync_error(db, str(exc))
    except (sqlite3.Error, OSError) as exc:
        logger.warning("DB error in handle_schedule_deleted: %s", exc)


async def handle_habit_changed(event: HabitChangedEvent) -> None:
    """EventBus subscriber: open isolated DB connection and sync habit with end_date to Google Tasks."""
    try:
        async with get_db_connection() as db:
            cfg = await get_google_runtime_config(db)
            if not cfg.enabled or not cfg.sync_tasks:
                return
            token = await get_valid_access_token(db)
            if not token:
                return
            habit = await get_habit(db, event.habit_id)
            if not habit:
                return
            try:
                from app.integrations.google.sync_service import sync_single_habit
                await sync_single_habit(db, habit, cfg, token)
            except (httpx.HTTPError, RuntimeError, ValueError) as exc:
                await record_sync_error(db, str(exc))
    except (sqlite3.Error, OSError) as exc:
        logger.warning("DB error in handle_habit_changed: %s", exc)


async def handle_habit_deleted(event: HabitDeletedEvent) -> None:
    """EventBus subscriber: open isolated DB connection and remove deleted habit's Google Task."""
    try:
        async with get_db_connection() as db:
            cfg = await get_google_runtime_config(db)
            if not cfg.enabled or not cfg.sync_tasks:
                return
            token = await get_valid_access_token(db)
            if not token:
                return
            ext_id = await find_sync_link(db, "habit", event.habit_id, "google_tasks")
            if not ext_id:
                return
            try:
                await delete_task(token, cfg.tasklist_id, ext_id)
                await remove_sync_link(db, "habit", event.habit_id, "google_tasks")
            except (httpx.HTTPError, RuntimeError, ValueError) as exc:
                await record_sync_error(db, str(exc))
    except (sqlite3.Error, OSError) as exc:
        logger.warning("DB error in handle_habit_deleted: %s", exc)
