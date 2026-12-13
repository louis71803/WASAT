"""Two-way incremental pull service for Google Calendar & Tasks with anti-loop protection."""

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

import aiosqlite
import httpx

from app.core.database import get_db_connection
from app.integrations.google.calendar_client import (
    SyncTokenExpiredError,
    list_events_incremental,
)
from app.integrations.google.oauth_base import (
    GoogleRuntimeConfig,
    get_google_runtime_config,
    upsert_google_setting,
)
from app.integrations.google.sync_handlers import record_sync_error
from app.integrations.google.tasks_client import list_tasks_incremental
from app.integrations.google.token_refresh import get_valid_access_token
from app.scheduler.schemas import ScheduleItemCreate, ScheduleItemUpdate
from app.scheduler.service import (
    create_schedule_item,
    delete_schedule_item,
    update_schedule_item,
)

logger = logging.getLogger("integrations.google.pull")
_sync_lock = asyncio.Lock()


def get_sync_lock() -> asyncio.Lock:
    """Module-level lock to prevent concurrent push and pull conflicts."""
    return _sync_lock


async def _find_link_by_ext_id(
    db: aiosqlite.Connection,
    provider: str,
    external_id: str,
) -> dict[str, Any] | None:
    cur = await db.execute(
        """
        SELECT id, entity_type, local_item_id, provider, external_id, external_etag, last_synced_at
        FROM external_sync_links
        WHERE provider = ? AND external_id = ?
        """,
        (provider, external_id),
    )
    row = await cur.fetchone()
    return dict(row) if row else None


async def _save_or_update_link(
    db: aiosqlite.Connection,
    entity_type: str,
    local_item_id: int,
    provider: str,
    external_id: str,
    etag: str | None,
) -> None:
    now_iso = datetime.now(UTC).isoformat(timespec="seconds")
    await db.execute(
        """
        INSERT INTO external_sync_links (
            entity_type, local_item_id, provider, external_id, external_etag, last_synced_at
        )
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(entity_type, local_item_id, provider) DO UPDATE SET
            external_id = excluded.external_id,
            external_etag = excluded.external_etag,
            last_synced_at = excluded.last_synced_at
        """,
        (entity_type, local_item_id, provider, external_id, etag, now_iso),
    )


async def _remove_link_by_id(db: aiosqlite.Connection, link_id: int) -> None:
    await db.execute("DELETE FROM external_sync_links WHERE id = ?", (link_id,))


async def pull_google_calendar_incremental(
    db: aiosqlite.Connection,
    cfg: GoogleRuntimeConfig,
    token: str,
) -> int:
    """Pull incremental events from Google Calendar; emit_event=False to prevent loops."""
    if not (cfg.enabled and cfg.bidirectional_enabled and cfg.sync_calendar):
        return 0

    sync_token = cfg.calendar_sync_token or None
    now_utc = datetime.now(UTC)
    time_min = (now_utc - timedelta(days=7)).isoformat()
    time_max = (now_utc + timedelta(days=90)).isoformat()

    try:
        items, next_sync = await list_events_incremental(
            token=token,
            calendar_id=cfg.calendar_id,
            sync_token=sync_token,
            time_min=time_min if not sync_token else None,
            time_max=time_max if not sync_token else None,
        )
    except SyncTokenExpiredError:
        logger.info("Google Calendar syncToken expired, resetting cursor...")
        await upsert_google_setting(db, "google_calendar_sync_token", "")
        await db.commit()
        items, next_sync = await list_events_incremental(
            token=token,
            calendar_id=cfg.calendar_id,
            sync_token=None,
            time_min=time_min,
            time_max=time_max,
        )

    pulled_count = 0
    for ev in items:
        ext_id = str(ev.get("id", ""))
        etag = ev.get("etag")
        status = ev.get("status", "confirmed")
        if not ext_id:
            continue

        link = await _find_link_by_ext_id(db, "google_calendar", ext_id)
        if link and link.get("external_etag") == etag:
            continue

        if status == "cancelled":
            if link:
                local_id = int(link["local_item_id"])
                await delete_schedule_item(db, local_id, emit_event=False)
                await _remove_link_by_id(db, int(link["id"]))
                pulled_count += 1
            continue

        summary = str(ev.get("summary", "（無標題日程）")).strip() or "（無標題日程）"
        description = str(ev.get("description") or "")
        start_obj = ev.get("start", {})
        end_obj = ev.get("end", {})
        start_at = start_obj.get("dateTime") or start_obj.get("date")
        end_at = end_obj.get("dateTime") or end_obj.get("date")

        if link:
            local_id = int(link["local_item_id"])
            patch = ScheduleItemUpdate(
                title=summary,
                description=description,
                start_at=start_at,
                end_at=end_at,
            )
            await update_schedule_item(db, local_id, patch, emit_event=False)
            await _save_or_update_link(db, "schedule_item", local_id, "google_calendar", ext_id, etag)
            pulled_count += 1
        else:
            item_req = ScheduleItemCreate(
                kind="schedule",
                title=summary,
                description=description,
                start_at=start_at,
                end_at=end_at,
            )
            created = await create_schedule_item(db, item_req, emit_event=False)
            await _save_or_update_link(db, "schedule_item", created.id, "google_calendar", ext_id, etag)
            pulled_count += 1

    if next_sync:
        await upsert_google_setting(db, "google_calendar_sync_token", next_sync)
    return pulled_count


async def pull_google_tasks_incremental(
    db: aiosqlite.Connection,
    cfg: GoogleRuntimeConfig,
    token: str,
) -> int:
    """Pull incremental tasks from Google Tasks; protect habits; emit_event=False."""
    if not (cfg.enabled and cfg.bidirectional_enabled and cfg.sync_tasks):
        return 0

    updated_min = cfg.tasks_last_pulled_at or None
    pull_started_at = datetime.now(UTC).isoformat(timespec="seconds")
    tasks = await list_tasks_incremental(
        token=token,
        tasklist_id=cfg.tasklist_id,
        updated_min=updated_min,
    )

    pulled_count = 0
    for t in tasks:
        ext_id = str(t.get("id", ""))
        etag = t.get("etag")
        is_deleted = bool(t.get("deleted", False))
        if not ext_id:
            continue

        link = await _find_link_by_ext_id(db, "google_tasks", ext_id)
        if link and link.get("external_etag") == etag:
            continue

        if link and link.get("entity_type") == "habit":
            if is_deleted:
                await _remove_link_by_id(db, int(link["id"]))
            else:
                await _save_or_update_link(db, "habit", int(link["local_item_id"]), "google_tasks", ext_id, etag)
            continue

        if is_deleted:
            if link:
                local_id = int(link["local_item_id"])
                await delete_schedule_item(db, local_id, emit_event=False)
                await _remove_link_by_id(db, int(link["id"]))
                pulled_count += 1
            continue

        title = str(t.get("title", "（無標題任務）")).strip() or "（無標題任務）"
        notes = str(t.get("notes") or "")
        due = t.get("due")
        target_status = "done" if t.get("status") == "completed" else "pending"

        if link:
            local_id = int(link["local_item_id"])
            patch = ScheduleItemUpdate(
                title=title,
                description=notes,
                start_at=due,
                status=target_status,  # type: ignore[arg-type]
            )
            await update_schedule_item(db, local_id, patch, emit_event=False)
            await _save_or_update_link(db, "schedule_item", local_id, "google_tasks", ext_id, etag)
            pulled_count += 1
        else:
            item_req = ScheduleItemCreate(
                kind="todo",
                title=title,
                description=notes,
                start_at=due,
                status=target_status,  # type: ignore[arg-type]
            )
            created = await create_schedule_item(db, item_req, emit_event=False)
            await _save_or_update_link(db, "schedule_item", created.id, "google_tasks", ext_id, etag)
            pulled_count += 1

    await upsert_google_setting(db, "google_tasks_last_pulled_at", pull_started_at)
    return pulled_count


async def run_google_pull_cycle() -> tuple[int, int]:
    """Execute complete pull cycle using isolated DB connection and concurrency lock."""
    async with get_sync_lock(), get_db_connection() as db:
        cfg = await get_google_runtime_config(db)
        if not (cfg.enabled and cfg.bidirectional_enabled):
            return 0, 0
        token = await get_valid_access_token(db)
        if not token:
            return 0, 0

        cal_count = 0
        task_count = 0
        try:
            cal_count = await pull_google_calendar_incremental(db, cfg, token)
        except (httpx.HTTPError, RuntimeError, ValueError) as exc:
            await record_sync_error(db, f"Pull Calendar error: {exc}")

        try:
            task_count = await pull_google_tasks_incremental(db, cfg, token)
        except (httpx.HTTPError, RuntimeError, ValueError) as exc:
            await record_sync_error(db, f"Pull Tasks error: {exc}")

        now_iso = datetime.now(UTC).isoformat(timespec="seconds")
        await upsert_google_setting(db, "google_last_synced_at", now_iso)
        await db.commit()
        return cal_count, task_count


__all__ = [
    "get_sync_lock",
    "pull_google_calendar_incremental",
    "pull_google_tasks_incremental",
    "run_google_pull_cycle",
]
