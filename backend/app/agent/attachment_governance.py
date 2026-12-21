"""Attachment governance: 30-day physical cleanup, deletion, monthly summary, and daily scheduler."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import aiosqlite
from apscheduler.triggers.cron import CronTrigger

from app.core.config import get_settings
from app.core.database import get_active_db_path, get_db_connection
from app.scheduler.engine import scheduler_engine

logger = logging.getLogger("agent.attachments")

ATTACHMENT_CLEANUP_JOB_ID = "attachment_daily_cleanup"
_attachments_dir_override: Path | None = None


def set_attachments_dir_override(path: Path | None) -> None:
    """Override the physical attachment root directory (used in tests for tmp_path isolation)."""
    global _attachments_dir_override
    _attachments_dir_override = path


def get_attachments_root() -> Path:
    """Return the active physical directory for `data/attachments/`."""
    if _attachments_dir_override is not None:
        return _attachments_dir_override
    return get_active_db_path().parent / "attachments"


def resolve_attachment_disk_path(storage_path: str) -> Path:
    """Resolve a DB POSIX `storage_path` safely inside `get_attachments_root()`."""
    clean = storage_path.strip().lstrip("/")
    rel = clean.removeprefix("attachments/")
    root = get_attachments_root().resolve()
    target = (root / Path(rel)).resolve()
    if not target.is_relative_to(root):
        raise ValueError(f"Unsafe attachment path outside attachments root: {storage_path}")
    return target


def utc_now_str(now_utc: datetime | None = None) -> str:
    """Return UTC ISO-8601 timestamp with trailing Z."""
    dt = now_utc or datetime.now(UTC)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def safe_unlink_attachment(storage_path: str) -> int:
    """Delete a physical file strictly under attachments root and return freed bytes."""
    try:
        disk_path = resolve_attachment_disk_path(storage_path)
    except ValueError:
        logger.warning("Refused to delete unsafe storage_path: %s", storage_path)
        return 0
    if not disk_path.exists() or not disk_path.is_file():
        return 0
    size = disk_path.stat().st_size
    disk_path.unlink(missing_ok=True)
    return size


async def is_auto_cleanup_enabled(db: aiosqlite.Connection) -> bool:
    """Return True unless `attachment_auto_cleanup_enabled` is explicitly disabled."""
    row = await (
        await db.execute("SELECT value FROM app_settings WHERE key = 'attachment_auto_cleanup_enabled'")
    ).fetchone()
    if not row:
        return True
    return str(row["value"]).strip().lower() not in ("0", "false", "no", "off")


async def purge_expired_attachments(
    db: aiosqlite.Connection,
    now_utc: datetime | None = None,
) -> dict[str, int]:
    """Delete expired unpinned physical files (preserving extracted_text) and >24h abandoned orphans."""
    ref_dt = now_utc or datetime.now(UTC)
    if ref_dt.tzinfo is None:
        ref_dt = ref_dt.replace(tzinfo=UTC)
    now_iso = utc_now_str(ref_dt)
    orphan_cutoff_iso = utc_now_str(ref_dt - timedelta(hours=24))

    orphan_rows = await (
        await db.execute(
            """
            SELECT id, storage_path FROM message_attachments
            WHERE message_id IS NULL
              AND extracted_text IS NULL
              AND is_pinned = 0
              AND created_at <= ?
            """,
            (orphan_cutoff_iso,),
        )
    ).fetchall()
    purged = 0
    freed = 0
    for r in orphan_rows:
        freed += safe_unlink_attachment(str(r["storage_path"]))
        await db.execute("DELETE FROM message_attachments WHERE id = ?", (int(r["id"]),))
        purged += 1

    rows = await (
        await db.execute(
            """
            SELECT id, storage_path, file_size FROM message_attachments
            WHERE is_pinned = 0 AND file_deleted_at IS NULL AND expires_at <= ?
            """,
            (now_iso,),
        )
    ).fetchall()
    for r in rows:
        freed += safe_unlink_attachment(str(r["storage_path"]))
        await db.execute(
            "UPDATE message_attachments SET file_deleted_at = ? WHERE id = ?",
            (now_iso, int(r["id"])),
        )
        purged += 1
    if purged:
        await db.commit()
    return {"purged_count": purged, "freed_bytes": freed}


async def delete_attachment_by_id(db: aiosqlite.Connection, attachment_id: int) -> bool:
    """Manually delete an attachment row and its physical file."""
    row = await (
        await db.execute("SELECT storage_path FROM message_attachments WHERE id = ?", (attachment_id,))
    ).fetchone()
    if not row:
        return False
    safe_unlink_attachment(str(row["storage_path"]))
    await db.execute("DELETE FROM message_attachments WHERE id = ?", (attachment_id,))
    await db.commit()
    return True


async def delete_attachments_for_conversation(db: aiosqlite.Connection, conversation_id: int) -> int:
    """Remove physical files and DB rows for all attachments belonging to a conversation."""
    rows = await (
        await db.execute(
            "SELECT id, storage_path FROM message_attachments WHERE conversation_id = ?",
            (conversation_id,),
        )
    ).fetchall()
    for r in rows:
        safe_unlink_attachment(str(r["storage_path"]))
    await db.execute("DELETE FROM message_attachments WHERE conversation_id = ?", (conversation_id,))
    return len(rows)


async def get_monthly_attachments_summary(db: aiosqlite.Connection, month_str: str) -> dict[str, Any]:
    """Read-only monthly attachment metrics and unpinned candidates for report review prompt."""
    rows = await (
        await db.execute(
            """
            SELECT id, filename, file_category, is_pinned, file_deleted_at, created_at
            FROM message_attachments
            WHERE substr(created_at, 1, 7) = ?
            ORDER BY id DESC
            """,
            (month_str,),
        )
    ).fetchall()
    by_category: dict[str, int] = {}
    pinned_count = 0
    unpinned_candidates: list[dict[str, Any]] = []
    for r in rows:
        cat = str(r["file_category"] or "other")
        by_category[cat] = by_category.get(cat, 0) + 1
        if r["is_pinned"]:
            pinned_count += 1
        elif r["file_deleted_at"] is None and len(unpinned_candidates) < 8:
            unpinned_candidates.append(
                {
                    "id": int(r["id"]),
                    "filename": str(r["filename"]),
                    "file_category": cat,
                    "created_at": str(r["created_at"]),
                }
            )
    return {
        "total_count": len(rows),
        "by_category": by_category,
        "pinned_count": pinned_count,
        "unpinned_count": len(rows) - pinned_count,
        "unpinned_candidates": unpinned_candidates,
    }


async def run_scheduled_attachment_cleanup() -> None:
    """Startup & daily scheduled job: purge expired unpinned physical files if enabled."""
    try:
        async with get_db_connection() as db:
            if not await is_auto_cleanup_enabled(db):
                return
            res = await purge_expired_attachments(db)
            if res["purged_count"] > 0:
                logger.info(
                    "Purged %d expired attachment files (%d bytes freed).",
                    res["purged_count"],
                    res["freed_bytes"],
                )
    except (aiosqlite.Error, OSError, ValueError) as exc:
        logger.warning("Scheduled attachment cleanup failed: %s", exc)


def register_attachment_cleanup_scheduler(tz_name: str | None = None) -> None:
    """Register daily 04:15 attachment cleanup job in APScheduler."""
    raw_tz = (tz_name or get_settings().wasat_timezone or "UTC").strip()
    try:
        tz = ZoneInfo(raw_tz)
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        tz = ZoneInfo("UTC")
    scheduler_engine.scheduler.add_job(
        run_scheduled_attachment_cleanup,
        trigger=CronTrigger(hour=4, minute=15, timezone=tz),
        id=ATTACHMENT_CLEANUP_JOB_ID,
        replace_existing=True,
    )
