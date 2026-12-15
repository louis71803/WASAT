"""Helper utilities for Google two-way pull: sync link persistence and calendar status resolution."""

from datetime import UTC, datetime, timedelta
from typing import Any

import aiosqlite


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
