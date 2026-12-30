"""Privacy-safe dynamic interest seed pool (depends strictly on core/ & web_radar/)."""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime, timedelta
from typing import Any

import aiosqlite

from app.web_radar.shared_topics import (
    compute_url_hash,
    count_shares_last_7_days,
    is_url_already_shared,
    list_recent_shared_topics,
    record_shared_topic,
    settle_shared_topic_feedback,
)

__all__ = [
    "compute_url_hash", "count_shares_last_7_days", "delete_interest_seed",
    "is_safe_public_interest_topic", "is_url_already_shared", "list_interest_seeds",
    "list_mature_interest_seeds", "list_recent_shared_topics", "record_interest_signal",
    "record_shared_topic", "set_interest_seed_cooldown", "settle_shared_topic_feedback",
    "update_interest_seed",
]

_PII_PATTERNS = (
    re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}"),
    re.compile(r"(?:https?://|www\.)", re.IGNORECASE),
    re.compile(r"\d{4,}"),
    re.compile(r"(?<![A-Za-z])[A-Za-z]{2}\d{2,4}(?!\d)"),
    re.compile(r"身分證|帳號|密碼|住址|銀行|保單|生日|薪水|餘額|信用卡"),
)


def _utc_now(now_utc: datetime | None = None) -> datetime:
    base = now_utc or datetime.now(UTC)
    return base.replace(tzinfo=UTC) if base.tzinfo is None else base.astimezone(UTC)


def _fmt_iso(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def is_safe_public_interest_topic(topic: str, blocked_names: set[str] | None = None) -> bool:
    """Ensure a topic is a clean 2..12 char public category with zero PII, URLs, or private names."""
    cleaned = (topic or "").strip()
    if not (2 <= len(cleaned) <= 12) or any(p.search(cleaned) for p in _PII_PATTERNS):
        return False
    if blocked_names:
        low = cleaned.lower()
        for raw_name in blocked_names:
            name = (raw_name or "").strip().lower()
            if name and (name == low or (len(name) >= 2 and name in low)):
                return False
    return True


def _row_to_seed(row: aiosqlite.Row) -> dict[str, Any]:
    d = dict(row)
    return {
        "id": int(d["id"]), "topic": str(d["topic"]),
        "affinity_score": round(float(d["affinity_score"]), 2), "mention_count": int(d["mention_count"]),
        "source_hint": str(d.get("source_hint") or ""), "ready_after": str(d["ready_after"]),
        "cooldown_until": str(d["cooldown_until"]) if d.get("cooldown_until") else None,
        "source": "user_explicit" if str(d.get("source")) == "user_explicit" else "auto_inferred",
        "muted": bool(d.get("muted", 0)), "created_at": str(d["created_at"]), "updated_at": str(d["updated_at"]),
    }


async def record_interest_signal(
    db: aiosqlite.Connection,
    *,
    topic: str,
    source_hint: str = "",
    delta: float = 2.5,
    is_event: bool = False,
    source: str = "auto_inferred",
    blocked_names: set[str] | None = None,
    now_utc: datetime | None = None,
) -> dict[str, Any] | None:
    """Create or accumulate a public interest seed with deterministic 24..72h maturation for auto signals."""
    clean_topic, clean_hint = (topic or "").strip(), (source_hint or "").strip()[:120]
    norm_source = "user_explicit" if source == "user_explicit" else "auto_inferred"
    if norm_source == "auto_inferred":
        if not is_safe_public_interest_topic(clean_topic, blocked_names=blocked_names):
            return None
    elif not is_safe_public_interest_topic(clean_topic, blocked_names=None):
        raise ValueError("興趣主題需為 2–12 字純公開大類詞，不可含網址、Email、長數字或隱私詞。")

    ref_utc = _utc_now(now_utc)
    now_iso = _fmt_iso(ref_utc)
    existing = await (await db.execute("SELECT * FROM interest_seeds WHERE topic = ?", (clean_topic,))).fetchone()
    if existing:
        new_score = max(0.0, min(10.0, float(existing["affinity_score"]) + float(delta) + (3.0 if is_event else 0.0)))
        new_count = int(existing["mention_count"]) + 1
        new_hint = clean_hint or str(existing["source_hint"] or "")
        if norm_source == "user_explicit":
            await db.execute(
                "UPDATE interest_seeds SET affinity_score = ?, mention_count = ?, source_hint = ?, "
                "ready_after = ?, cooldown_until = NULL, source = 'user_explicit', muted = 0, updated_at = ? WHERE id = ?",
                (max(8.0, new_score), new_count, new_hint, now_iso, now_iso, existing["id"]),
            )
        else:
            await db.execute(
                "UPDATE interest_seeds SET affinity_score = ?, mention_count = ?, source_hint = ?, updated_at = ? WHERE id = ?",
                (new_score, new_count, new_hint, now_iso, existing["id"]),
            )
        await db.commit()
        row = await (await db.execute("SELECT * FROM interest_seeds WHERE id = ?", (existing["id"],))).fetchone()
        return _row_to_seed(row) if row else None

    if norm_source == "user_explicit":
        init_score, ready_iso = 8.0, now_iso
    else:
        init_score = max(0.0, min(10.0, 3.5 + (3.0 if is_event else 0.0)))
        digest = hashlib.sha256(clean_topic.encode("utf-8")).hexdigest()
        jitter_h = int(digest[:4], 16) % 49
        jitter_m = 0 if jitter_h == 48 else (int(digest[4:6], 16) % 60)
        ready_iso = _fmt_iso(ref_utc + timedelta(hours=24 + jitter_h, minutes=jitter_m))

    cur = await db.execute(
        "INSERT INTO interest_seeds (topic, affinity_score, mention_count, source_hint, ready_after, "
        "cooldown_until, source, muted, created_at, updated_at) VALUES (?, ?, 1, ?, ?, NULL, ?, 0, ?, ?)",
        (clean_topic, init_score, clean_hint, ready_iso, norm_source, now_iso, now_iso),
    )
    await db.commit()
    row = await (await db.execute("SELECT * FROM interest_seeds WHERE id = ?", (cur.lastrowid,))).fetchone()
    return _row_to_seed(row) if row else None


async def list_interest_seeds(
    db: aiosqlite.Connection, *, include_muted: bool = True, limit: int = 50
) -> list[dict[str, Any]]:
    """Return interest seeds ordered by active first, then affinity_score descending."""
    where = "" if include_muted else "WHERE muted = 0"
    rows = await (
        await db.execute(
            f"SELECT * FROM interest_seeds {where} ORDER BY muted ASC, affinity_score DESC, updated_at DESC LIMIT ?",
            (max(1, min(100, limit)),),
        )
    ).fetchall()
    return [_row_to_seed(r) for r in rows]


async def update_interest_seed(
    db: aiosqlite.Connection, seed_id: int, *,
    muted: bool | None = None, affinity_score: float | None = None,
    clear_cooldown: bool = False, now_utc: datetime | None = None,
) -> dict[str, Any] | None:
    """Update mute state, score, or cooldown of an existing interest seed."""
    existing = await (await db.execute("SELECT * FROM interest_seeds WHERE id = ?", (seed_id,))).fetchone()
    if not existing:
        return None
    new_muted = int(muted) if muted is not None else int(existing["muted"])
    new_score = max(0.0, min(10.0, float(affinity_score))) if affinity_score is not None else float(existing["affinity_score"])
    new_cd = None if clear_cooldown else existing["cooldown_until"]
    await db.execute(
        "UPDATE interest_seeds SET muted = ?, affinity_score = ?, cooldown_until = ?, updated_at = ? WHERE id = ?",
        (new_muted, new_score, new_cd, _fmt_iso(_utc_now(now_utc)), seed_id),
    )
    await db.commit()
    row = await (await db.execute("SELECT * FROM interest_seeds WHERE id = ?", (seed_id,))).fetchone()
    return _row_to_seed(row) if row else None


async def delete_interest_seed(db: aiosqlite.Connection, seed_id: int) -> bool:
    """Delete an interest seed by ID."""
    cur = await db.execute("DELETE FROM interest_seeds WHERE id = ?", (seed_id,))
    await db.commit()
    return (cur.rowcount or 0) > 0


async def set_interest_seed_cooldown(
    db: aiosqlite.Connection, seed_id: int, *, hours: int, now_utc: datetime | None = None
) -> None:
    """Set cooldown_until on a seed after sharing or editorial rejection."""
    ref = _utc_now(now_utc)
    await db.execute(
        "UPDATE interest_seeds SET cooldown_until = ?, updated_at = ? WHERE id = ?",
        (_fmt_iso(ref + timedelta(hours=max(1, hours))), _fmt_iso(ref), seed_id),
    )
    await db.commit()


async def list_mature_interest_seeds(
    db: aiosqlite.Connection, *, min_score: float = 7.5, now_utc: datetime | None = None, limit: int = 3
) -> list[dict[str, Any]]:
    """Return unmuted seeds meeting score threshold, maturation window, and cooldown expiry."""
    now_iso = _fmt_iso(_utc_now(now_utc))
    rows = await (
        await db.execute(
            "SELECT * FROM interest_seeds WHERE muted = 0 AND affinity_score >= ? AND ready_after <= ? "
            "AND (cooldown_until IS NULL OR cooldown_until <= ?) ORDER BY affinity_score DESC, updated_at ASC LIMIT ?",
            (min_score, now_iso, now_iso, max(1, min(20, limit))),
        )
    ).fetchall()
    return [_row_to_seed(r) for r in rows]
