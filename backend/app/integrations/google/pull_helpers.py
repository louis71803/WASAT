"""Helper utilities for Google two-way pull: sync link persistence and calendar status resolution."""

import re
from datetime import UTC, datetime, timedelta
from typing import Any

import aiosqlite

_GOOGLE_TASK_DATE_ONLY_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})T00:00:00(?:\.\d+)?Z$")


def normalize_google_task_due(due_raw: str | None) -> str | None:
    """Convert Google Tasks RFC3339 midnight-UTC due stamp into YYYY-MM-DD date string."""
    if not due_raw or not str(due_raw).strip():
        return None
    cleaned = str(due_raw).strip()
    matched = _GOOGLE_TASK_DATE_ONLY_RE.match(cleaned)
    if matched:
        return matched.group(1)
    if len(cleaned) == 10 and cleaned[4] == "-" and cleaned[7] == "-":
        return cleaned
    return cleaned


def resolve_task_pull_start_at(
    due_raw: str | None,
    existing_start_at: str | None = None,
    existing_remind_at: str | None = None,
) -> str | None:
    """Preserve local time-of-day when Google Tasks date-only due matches the existing local date."""
    due_norm = normalize_google_task_due(due_raw)
    if due_norm is None:
        return None
    clean_prev_start = (existing_start_at or "").strip() or None
    if clean_prev_start and _GOOGLE_TASK_DATE_ONLY_RE.match(clean_prev_start):
        clean_prev_start = None
    clean_prev_remind = (existing_remind_at or "").strip() or None

    if len(due_norm) == 10:
        if clean_prev_start and clean_prev_start[:10] == due_norm:
            return clean_prev_start
        if clean_prev_start is None and clean_prev_remind and clean_prev_remind[:10] == due_norm:
            return None
    return due_norm


async def find_link_by_ext_id(
    db: aiosqlite.Connection,
    provider: str,
    external_id: str,
) -> dict[str, Any] | None:
    """Lookup an external_sync_links record by provider and external_id."""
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


async def save_or_update_link(
    db: aiosqlite.Connection,
    entity_type: str,
    local_item_id: int,
    provider: str,
    external_id: str,
    etag: str | None,
) -> None:
    """Upsert an external_sync_links record with latest ETag and timestamp."""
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


async def remove_link_by_id(db: aiosqlite.Connection, link_id: int) -> None:
    """Delete an external_sync_links record by primary key."""
    await db.execute("DELETE FROM external_sync_links WHERE id = ?", (link_id,))


def resolve_calendar_event_status(
    start_at: str | None,
    end_at: str | None,
    now_utc: datetime,
) -> str:
    """Return 'done' if a Google Calendar event has already ended, otherwise 'pending'."""
    boundary_raw = end_at or start_at
    if not boundary_raw:
        return "pending"
    clean = str(boundary_raw).strip()
    try:
        if len(clean) == 10:
            end_dt = datetime.strptime(clean, "%Y-%m-%d").replace(tzinfo=UTC)
            if not end_at or (start_at and str(start_at).strip() == clean):
                end_dt += timedelta(days=1)
        else:
            end_dt = datetime.fromisoformat(clean)
            end_dt = end_dt.replace(tzinfo=UTC) if end_dt.tzinfo is None else end_dt.astimezone(UTC)
        return "done" if end_dt < now_utc else "pending"
    except ValueError:
        return "pending"
