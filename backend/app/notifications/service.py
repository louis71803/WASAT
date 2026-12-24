"""Business logic for standalone notifications, lazy expiration, acknowledgement, and stats."""

from datetime import UTC, datetime, timedelta
from typing import Literal

import aiosqlite

from app.core.events import NotificationAckedEvent, event_bus
from app.notifications.schemas import (
    NotificationItem,
    NotificationListResponse,
    NotificationStatsResponse,
    SourceTypeStats,
)
from app.notifications.sync_hooks import bind_notification_schedule_sync


def _utc_now(now_utc: datetime | None = None) -> datetime:
    base = now_utc or datetime.now(UTC)
    return base.replace(tzinfo=UTC) if base.tzinfo is None else base.astimezone(UTC)


def _fmt_utc(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _row_to_item(row: aiosqlite.Row) -> NotificationItem:
    return NotificationItem(
        id=int(row["id"]),
        source_type=str(row["source_type"]),
        source_id=int(row["source_id"]) if row["source_id"] is not None else None,
        title=str(row["title"]),
        message=str(row["message"]),
        avatar_mood=str(row["avatar_mood"] or "happy"),
        status=str(row["status"]),  # type: ignore[arg-type]
        ack_channel=str(row["ack_channel"]) if row["ack_channel"] is not None else None,
        created_at=str(row["created_at"]),
        expires_at=str(row["expires_at"]) if row["expires_at"] is not None else None,
        responded_at=str(row["responded_at"]) if row["responded_at"] is not None else None,
    )


async def expire_stale_notifications(db: aiosqlite.Connection, now_utc: datetime | None = None) -> int:
    """Mark overdue pending notifications as expired without taking a write lock when none exist."""
    now_str = _fmt_utc(_utc_now(now_utc))
    check_cur = await db.execute(
        "SELECT 1 FROM notifications WHERE status = 'pending' AND expires_at IS NOT NULL AND expires_at < ? LIMIT 1",
        (now_str,),
    )
    if await check_cur.fetchone() is None:
        return 0
    cur = await db.execute(
        """
        UPDATE notifications
        SET status = 'expired', ack_channel = 'system', responded_at = COALESCE(responded_at, ?)
        WHERE status = 'pending' AND expires_at IS NOT NULL AND expires_at < ?
        """,
        (now_str, now_str),
    )
    await db.commit()
    return int(cur.rowcount or 0)


async def create_notification(
    db: aiosqlite.Connection,
    source_type: str,
    title: str,
    message: str,
    *,
    source_id: int | None = None,
    avatar_mood: str = "happy",
    ttl_hours: int | None = 6,
    now_utc: datetime | None = None,
) -> NotificationItem:
    """Create a pending notification record with optional UTC expiration."""
    now_dt = _utc_now(now_utc)
    await expire_stale_notifications(db, now_utc=now_dt)
    created_str = _fmt_utc(now_dt)
    expires_str = _fmt_utc(now_dt + timedelta(hours=ttl_hours)) if ttl_hours and ttl_hours > 0 else None

    cur = await db.execute(
        """
        INSERT INTO notifications (
            source_type, source_id, title, message, avatar_mood,
            status, ack_channel, created_at, expires_at, responded_at
        )
        VALUES (?, ?, ?, ?, ?, 'pending', NULL, ?, ?, NULL)
        """,
        (source_type, source_id, title.strip(), message.strip(), avatar_mood, created_str, expires_str),
    )
    await db.commit()
    row = await (await db.execute("SELECT * FROM notifications WHERE id = ?", (int(cur.lastrowid or 1),))).fetchone()
    assert row is not None
    return _row_to_item(row)


async def list_notifications(
    db: aiosqlite.Connection,
    status: str = "all",
    limit: int = 30,
    now_utc: datetime | None = None,
) -> NotificationListResponse:
    """List notifications with lazy expiration and accurate pending_count."""
    await expire_stale_notifications(db, now_utc=now_utc)
    cnt_row = await (await db.execute("SELECT COUNT(*) AS cnt FROM notifications WHERE status = 'pending'")).fetchone()
    pending_count = int(cnt_row["cnt"]) if cnt_row else 0

    if status and status != "all":
        cur = await db.execute(
            "SELECT * FROM notifications WHERE status = ? ORDER BY created_at DESC, id DESC LIMIT ?",
            (status, limit),
        )
    else:
        cur = await db.execute("SELECT * FROM notifications ORDER BY created_at DESC, id DESC LIMIT ?", (limit,))
    return NotificationListResponse(items=[_row_to_item(r) for r in await cur.fetchall()], pending_count=pending_count)


async def list_recent_pending_notifications(
    db: aiosqlite.Connection,
    *,
    hours: int = 6,
    limit: int = 3,
    now_utc: datetime | None = None,
) -> list[NotificationItem]:
    """Return up to N recent pending notifications within the last K hours for Agent context."""
    now_dt = _utc_now(now_utc)
    await expire_stale_notifications(db, now_utc=now_dt)
    cutoff_str = _fmt_utc(now_dt - timedelta(hours=hours))
    cur = await db.execute(
        "SELECT * FROM notifications WHERE status = 'pending' AND created_at >= ? ORDER BY created_at DESC, id DESC LIMIT ?",
        (cutoff_str, limit),
    )
    return [_row_to_item(r) for r in await cur.fetchall()]


async def acknowledge_notification(
    db: aiosqlite.Connection,
    notification_id: int,
    status: Literal["done", "dismissed"],
    channel: str = "web",
    now_utc: datetime | None = None,
) -> NotificationItem | None:
    """Mark a notification done or dismissed and publish NotificationAckedEvent."""
    now_dt = _utc_now(now_utc)
    if not await (await db.execute("SELECT id FROM notifications WHERE id = ?", (notification_id,))).fetchone():
        return None
    await db.execute(
        "UPDATE notifications SET status = ?, ack_channel = ?, responded_at = ? WHERE id = ?",
        (status, channel, _fmt_utc(now_dt), notification_id),
    )
    await db.commit()
    row = await (await db.execute("SELECT * FROM notifications WHERE id = ?", (notification_id,))).fetchone()
    if not row:
        return None
    item = _row_to_item(row)
    await event_bus.publish(
        NotificationAckedEvent(
            notification_id=item.id,
            status=status,
            channel=channel,
            source_type=item.source_type,
            source_id=item.source_id,
        )
    )
    return item


async def acknowledge_matching_notification(
    db: aiosqlite.Connection,
    *,
    keyword: str | None = None,
    notification_id: int | None = None,
    status: Literal["done", "dismissed"] = "done",
    channel: str = "discord",
    now_utc: datetime | None = None,
) -> NotificationItem | None:
    """Acknowledge a notification by explicit ID or best-matching recent pending item (within 6h)."""
    now_dt = _utc_now(now_utc)
    await expire_stale_notifications(db, now_utc=now_dt)
    if notification_id is not None:
        return await acknowledge_notification(db, notification_id, status, channel=channel, now_utc=now_dt)

    recent = await list_recent_pending_notifications(db, hours=6, limit=15, now_utc=now_dt)
    if not recent:
        return None

    kw = (keyword or "").strip().lower()
    target: NotificationItem | None = None
    if kw:
        target = next((i for i in recent if kw in i.title.lower() or kw in i.message.lower()), None)
        if target is None:
            tokens = [t for t in kw.replace("、", " ").replace("，", " ").split() if t]
            scored = [(sum(1 for t in tokens if t in f"{i.title} {i.message}".lower()), i) for i in recent]
            best_score, best_item = max(scored, key=lambda pair: pair[0], default=(0, None))
            target = best_item if best_score > 0 else None
    else:
        target = recent[0]
    if target is None:
        return None
    return await acknowledge_notification(db, target.id, status, channel=channel, now_utc=now_dt)


def _compute_rate(done: int, dismissed: int, expired: int) -> float:
    closed = done + dismissed + expired
    return round(done / closed, 4) if closed > 0 else 0.0


async def get_notification_stats(
    db: aiosqlite.Connection,
    days: int = 30,
    now_utc: datetime | None = None,
) -> NotificationStatsResponse:
    """Compute overall and per-source_type fulfillment statistics over the past N days."""
    now_dt = _utc_now(now_utc)
    await expire_stale_notifications(db, now_utc=now_dt)
    cutoff_str = _fmt_utc(now_dt - timedelta(days=days))
    cur = await db.execute(
        "SELECT source_type, status, COUNT(*) AS cnt FROM notifications WHERE created_at >= ? GROUP BY source_type, status",
        (cutoff_str,),
    )
    totals = {"done": 0, "dismissed": 0, "expired": 0, "pending": 0}
    grouped: dict[str, dict[str, int]] = {}
    for r in await cur.fetchall():
        st_type, st_val, cnt = str(r["source_type"]), str(r["status"]), int(r["cnt"])
        bucket = grouped.setdefault(st_type, {"done": 0, "dismissed": 0, "expired": 0, "pending": 0})
        if st_val in bucket:
            bucket[st_val] += cnt
            totals[st_val] += cnt

    by_source = {
        k: SourceTypeStats(
            total=sum(v.values()),
            done=v["done"],
            dismissed=v["dismissed"],
            expired=v["expired"],
            pending=v["pending"],
            completion_rate=_compute_rate(v["done"], v["dismissed"], v["expired"]),
        )
        for k, v in grouped.items()
    }
    return NotificationStatsResponse(
        days=days,
        total=sum(totals.values()),
        done=totals["done"],
        dismissed=totals["dismissed"],
        expired=totals["expired"],
        pending=totals["pending"],
        completion_rate=_compute_rate(totals["done"], totals["dismissed"], totals["expired"]),
        by_source_type=by_source,
    )


__all__ = [
    "acknowledge_matching_notification",
    "acknowledge_notification",
    "bind_notification_schedule_sync",
    "create_notification",
    "expire_stale_notifications",
    "get_notification_stats",
    "list_notifications",
    "list_recent_pending_notifications",
]
