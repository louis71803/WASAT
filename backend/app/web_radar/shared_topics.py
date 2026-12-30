"""Global cross-persona shared-topic deduplication and idempotent feedback settlement."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any

import aiosqlite

from app.web_radar.firewall import normalize_url_key


def _utc_now(now_utc: datetime | None = None) -> datetime:
    base = now_utc or datetime.now(UTC)
    return base.replace(tzinfo=UTC) if base.tzinfo is None else base.astimezone(UTC)


def _fmt_iso(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def compute_url_hash(url: str) -> str:
    """Compute SHA-256 hash over normalized URL key for cross-persona global deduplication."""
    key = normalize_url_key(url) or (url or "").strip()
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def _row_to_shared(row: aiosqlite.Row) -> dict[str, Any]:
    d = dict(row)
    return {
        "id": int(d["id"]),
        "url_hash": str(d["url_hash"]),
        "url": str(d["url"]),
        "title": str(d["title"]),
        "topic": str(d["topic"]),
        "persona_id": int(d["persona_id"]) if d.get("persona_id") is not None else None,
        "notification_id": int(d["notification_id"]) if d.get("notification_id") is not None else None,
        "message_id": int(d["message_id"]) if d.get("message_id") is not None else None,
        "feedback_score": int(d.get("feedback_score", 0)),
        "feedback_settled": bool(d.get("feedback_settled", 0)),
        "shared_at": str(d["shared_at"]),
    }


async def is_url_already_shared(db: aiosqlite.Connection, url: str) -> bool:
    """Check whether normalized URL has already been shared by any persona."""
    row = await (
        await db.execute("SELECT 1 FROM shared_topics WHERE url_hash = ? LIMIT 1", (compute_url_hash(url),))
    ).fetchone()
    return row is not None


async def record_shared_topic(
    db: aiosqlite.Connection,
    *,
    url: str,
    title: str,
    topic: str,
    persona_id: int | None = None,
    notification_id: int | None = None,
    message_id: int | None = None,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Persist a shared topic row for cross-persona dedupe and feedback settlement."""
    url_hash = compute_url_hash(url)
    shared_iso = _fmt_iso(_utc_now(now_utc))
    cur = await db.execute(
        """
        INSERT INTO shared_topics (
            url_hash, url, title, topic, persona_id, notification_id, message_id,
            feedback_score, feedback_settled, shared_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, 0, 0, ?)
        """,
        (url_hash, url.strip(), title.strip()[:240], topic.strip()[:32], persona_id, notification_id, message_id, shared_iso),
    )
    await db.commit()
    row = await (await db.execute("SELECT * FROM shared_topics WHERE id = ?", (cur.lastrowid,))).fetchone()
    assert row is not None
    return _row_to_shared(row)


async def list_recent_shared_topics(db: aiosqlite.Connection, *, limit: int = 10) -> list[dict[str, Any]]:
    """Return recent shared topics ordered newest first."""
    rows = await (
        await db.execute("SELECT * FROM shared_topics ORDER BY shared_at DESC, id DESC LIMIT ?", (max(1, min(50, limit)),))
    ).fetchall()
    return [_row_to_shared(r) for r in rows]


async def count_shares_last_7_days(db: aiosqlite.Connection, *, now_utc: datetime | None = None) -> int:
    """Count shared topics sent within the trailing 7 days."""
    cutoff_iso = _fmt_iso(_utc_now(now_utc) - timedelta(days=7))
    row = await (await db.execute("SELECT COUNT(*) AS cnt FROM shared_topics WHERE shared_at >= ?", (cutoff_iso,))).fetchone()
    return int(row["cnt"]) if row else 0


async def settle_shared_topic_feedback(
    db: aiosqlite.Connection,
    *,
    shared_topic_id: int,
    positive: bool,
    now_utc: datetime | None = None,
) -> bool:
    """Idempotently settle positive/negative feedback and apply 30-day cooldown after 2 consecutive skips."""
    cur = await db.execute(
        "UPDATE shared_topics SET feedback_score = ?, feedback_settled = 1 WHERE id = ? AND feedback_settled = 0",
        (1 if positive else -1, shared_topic_id),
    )
    if (cur.rowcount or 0) == 0:
        return False
    row = await (await db.execute("SELECT topic FROM shared_topics WHERE id = ?", (shared_topic_id,))).fetchone()
    if not row:
        await db.commit()
        return True
    topic, ref = str(row["topic"]), _utc_now(now_utc)
    now_iso = _fmt_iso(ref)
    if positive:
        await db.execute(
            "UPDATE interest_seeds SET affinity_score = MIN(10.0, affinity_score + 1.5), updated_at = ? WHERE topic = ?",
            (now_iso, topic),
        )
    else:
        recent = await (
            await db.execute(
                "SELECT feedback_score FROM shared_topics WHERE topic = ? AND feedback_settled = 1 ORDER BY id DESC LIMIT 2",
                (topic,),
            )
        ).fetchall()
        if len(recent) == 2 and all(int(r["feedback_score"]) == -1 for r in recent):
            cd_iso = _fmt_iso(ref + timedelta(days=30))
            await db.execute(
                "UPDATE interest_seeds SET affinity_score = MAX(0.0, affinity_score - 3.0), cooldown_until = ?, updated_at = ? WHERE topic = ?",
                (cd_iso, now_iso, topic),
            )
    await db.commit()
    return True
