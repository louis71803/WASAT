"""Core single-item push and manual batch synchronization for Google Calendar & Tasks."""

from datetime import UTC, datetime

import aiosqlite
import httpx

from app.core.events import (
    EventBus,
    HabitChangedEvent,
    HabitDeletedEvent,
    ScheduleChangedEvent,
    ScheduleDeletedEvent,
    event_bus,
)
from app.habits.schemas import HabitResponse
from app.habits.service import list_habits
from app.integrations.google.calendar_client import delete_event, upsert_event
from app.integrations.google.oauth_base import (
    GoogleRuntimeConfig,
    get_google_runtime_config,
    upsert_google_setting,
)
from app.integrations.google.schemas import GoogleSyncNowResponse
from app.integrations.google.sync_handlers import (
    find_sync_link,
    get_timezone,
    handle_habit_changed,
    handle_habit_deleted,
    handle_schedule_changed,
    handle_schedule_deleted,
    record_sync_error,
    remove_sync_link,
)
from app.integrations.google.tasks_client import delete_task, upsert_task
from app.integrations.google.token_refresh import get_valid_access_token
from app.scheduler.schemas import ScheduleItemResponse
from app.scheduler.service import list_schedule_items


async def save_sync_link(
    db: aiosqlite.Connection,
    entity_type: str,
    local_item_id: int,
    provider: str,
    external_id: str,
    etag: str | None,
) -> None:
    """Insert or update external sync mapping in external_sync_links."""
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
    await upsert_google_setting(db, "google_last_synced_at", now_iso)
    await upsert_google_setting(db, "google_last_error", "")
    await db.commit()


async def sync_single_schedule_item(
    db: aiosqlite.Connection,
    item: ScheduleItemResponse,
    cfg: GoogleRuntimeConfig,
    token: str,
    tz_str: str,
) -> str | None:
    """Push a single schedule_item to Google Calendar (schedule) or Google Tasks (todo/reminder)."""
    if item.kind == "schedule":
        if not cfg.sync_calendar:
            return None
        provider = "google_calendar"
        ext_id = await find_sync_link(db, "schedule_item", item.id, provider)
        if item.status == "cancelled":
            if ext_id:
                await delete_event(token, cfg.calendar_id, ext_id)
                await remove_sync_link(db, "schedule_item", item.id, provider)
            return None
        new_ext_id, etag = await upsert_event(
            token, cfg.calendar_id, item, tz_str, external_id=ext_id
        )
        await save_sync_link(db, "schedule_item", item.id, provider, new_ext_id, etag)
        return "event"

    if not cfg.sync_tasks:
        return None
    provider = "google_tasks"
    ext_id = await find_sync_link(db, "schedule_item", item.id, provider)
    if item.status == "cancelled":
        if ext_id:
            await delete_task(token, cfg.tasklist_id, ext_id)
            await remove_sync_link(db, "schedule_item", item.id, provider)
        return None

    due_val = item.start_at or item.remind_at
    new_ext_id, etag = await upsert_task(
        token=token,
        tasklist_id=cfg.tasklist_id,
        title=item.title,
        notes=item.description or "",
        due_iso=due_val,
        completed=(item.status == "done"),
        external_id=ext_id,
    )
    await save_sync_link(db, "schedule_item", item.id, provider, new_ext_id, etag)
    return "task"


async def sync_single_habit(
    db: aiosqlite.Connection,
    habit: HabitResponse,
    cfg: GoogleRuntimeConfig,
    token: str,
) -> bool:
    """Push a habit with end_date to Google Tasks (entity_type='habit', provider='google_tasks')."""
    if not cfg.sync_tasks:
        return False
    provider = "google_tasks"
    ext_id = await find_sync_link(db, "habit", habit.id, provider)

    if habit.archived or not habit.end_date:
        if ext_id:
            await delete_task(token, cfg.tasklist_id, ext_id)
            await remove_sync_link(db, "habit", habit.id, provider)
        return False

    title = f"{habit.icon} {habit.name}（每日 {habit.target_per_day}{habit.unit}）"
    notes = f"W.A.S.A.T. 習慣挑戰目標（截止日：{habit.end_date}）"
    new_ext_id, etag = await upsert_task(
        token=token,
        tasklist_id=cfg.tasklist_id,
        title=title,
        notes=notes,
        due_iso=habit.end_date,
        completed=False,
        external_id=ext_id,
    )
    await save_sync_link(db, "habit", habit.id, provider, new_ext_id, etag)
    return True


async def sync_all_now(db: aiosqlite.Connection) -> GoogleSyncNowResponse:
    """Manually push all active schedule items (within 90 days) and end_date habits to Google."""
    cfg = await get_google_runtime_config(db)
    if not cfg.enabled:
        return GoogleSyncNowResponse(errors=["請先啟用 Google 同步總開關。"])
    token = await get_valid_access_token(db)
    if not token:
        status_err = (await get_google_runtime_config(db)).last_error or "尚未完成 Google OAuth 授權連線。"
        return GoogleSyncNowResponse(errors=[status_err])

    tz_str = await get_timezone(db)
    synced_events = 0
    synced_tasks = 0
    errors: list[str] = []

    items = await list_schedule_items(db, within_days=90)
    for item in items:
        if item.status == "cancelled":
            continue
        try:
            kind_synced = await sync_single_schedule_item(db, item, cfg, token, tz_str)
            if kind_synced == "event":
                synced_events += 1
            elif kind_synced == "task":
                synced_tasks += 1
        except (httpx.HTTPError, RuntimeError, ValueError) as exc:
            err_str = f"Schedule #{item.id} ({item.title}): {exc}"
            errors.append(err_str)
            await record_sync_error(db, err_str)

    if cfg.sync_tasks:
        habits = await list_habits(db, include_archived=False)
        for h in habits:
            if not h.end_date:
                continue
            try:
                if await sync_single_habit(db, h, cfg, token):
                    synced_tasks += 1
            except (httpx.HTTPError, RuntimeError, ValueError) as exc:
                err_str = f"Habit #{h.id} ({h.name}): {exc}"
                errors.append(err_str)
                await record_sync_error(db, err_str)

    return GoogleSyncNowResponse(
        synced_events=synced_events,
        synced_tasks=synced_tasks,
        errors=errors,
    )


def bind_google_sync_event_bus(bus: EventBus | None = None) -> None:
    """Register Google one-way push handlers on the central EventBus."""
    target_bus = bus or event_bus
    target_bus.subscribe(ScheduleChangedEvent, handle_schedule_changed)
    target_bus.subscribe(ScheduleDeletedEvent, handle_schedule_deleted)
    target_bus.subscribe(HabitChangedEvent, handle_habit_changed)
    target_bus.subscribe(HabitDeletedEvent, handle_habit_deleted)
