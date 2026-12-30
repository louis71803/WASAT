"""Shared Layer-A open-loop life events (unresolved real-life matters worth gentle follow-up)."""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime, timedelta
from difflib import SequenceMatcher
from typing import Any

import aiosqlite

from app.agent.tombstones import is_blocked_by_tombstones

VALID_OPEN_LOOP_CATEGORIES = ("work_study", "health", "relationship", "decision", "life")
_NORM_RE = re.compile(r"[\s\W_]+", re.UNICODE)
_SELECT_LOOP = (
    "SELECT o.*, p.name AS origin_persona_name FROM open_loops o "
    "LEFT JOIN personas p ON p.id = o.origin_persona_id "
)


def _utc_now(now_utc: datetime | None = None) -> datetime:
    base = now_utc or datetime.now(UTC)
    return base.replace(tzinfo=UTC) if base.tzinfo is None else base.astimezone(UTC)


def _iso_utc(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _titles_similar(a: str, b: str) -> bool:
    na, nb = _NORM_RE.sub("", (a or "").strip().lower()), _NORM_RE.sub("", (b or "").strip().lower())
    if not na or not nb:
        return False
    if na == nb:
        return True
    shorter, longer = (na, nb) if len(na) <= len(nb) else (nb, na)
    return (len(shorter) >= 4 and shorter in longer) or SequenceMatcher(None, na, nb).ratio() >= 0.82


def _add_natural_offset(base_utc: datetime, seed: str, delay_hours: int) -> datetime:
    """Apply delay_hours + deterministic +7..+43m jitter, never landing on :00."""
    digest = hashlib.sha256((seed or "loop").encode("utf-8")).digest()
    jitter_min = 7 + (int.from_bytes(digest[:4], "big") % 37)
    target = base_utc + timedelta(hours=max(1, int(delay_hours)), minutes=jitter_min)
    return target + timedelta(minutes=7) if target.minute == 0 else target


def _row_to_dict(row: aiosqlite.Row) -> dict[str, Any]:
    d = dict(row)
    return {
        "id": int(d["id"]), "title": str(d["title"]), "context_note": str(d.get("context_note") or ""),
        "category": str(d.get("category") or "life"), "status": str(d.get("status") or "open"),
        "follow_up_after": str(d["follow_up_after"]), "expires_at": str(d["expires_at"]),
        "origin_persona_id": int(d["origin_persona_id"]) if d.get("origin_persona_id") is not None else None,
        "origin_persona_name": str(d["origin_persona_name"]) if d.get("origin_persona_name") else None,
        "follow_up_count": int(d.get("follow_up_count") or 0),
        "last_followed_up_at": str(d["last_followed_up_at"]) if d.get("last_followed_up_at") else None,
        "resolution_note": str(d.get("resolution_note") or ""),
        "created_at": str(d["created_at"]), "updated_at": str(d["updated_at"]),
    }


async def _fetch_loop_by_id(db: aiosqlite.Connection, loop_id: int) -> dict[str, Any] | None:
    row = await (await db.execute(f"{_SELECT_LOOP} WHERE o.id = ?", (loop_id,))).fetchone()
    return _row_to_dict(row) if row else None


async def expire_stale_open_loops(db: aiosqlite.Connection, now_utc: datetime | None = None) -> int:
    """Batch-mark open/followed_up loops past expires_at as expired."""
    now_iso = _iso_utc(_utc_now(now_utc))
    cur = await db.execute(
        "UPDATE open_loops SET status = 'expired', updated_at = ? "
        "WHERE status IN ('open', 'followed_up') AND expires_at <= ?",
        (now_iso, now_iso),
    )
    if cur.rowcount:
        await db.commit()
    return int(cur.rowcount or 0)


async def create_open_loop(
    db: aiosqlite.Connection,
    *,
    title: str,
    context_note: str = "",
    category: str = "life",
    follow_up_after_hours: int = 24,
    expires_in_days: int = 14,
    origin_persona_id: int | None = None,
    now_utc: datetime | None = None,
) -> dict[str, Any] | None:
    """Create or deduplicate an open loop with non-clock jitter and tombstone guard."""
    clean_title, clean_note = (title or "").strip()[:60], (context_note or "").strip()[:180]
    if not clean_title or await is_blocked_by_tombstones(db, [clean_title, clean_note]):
        return None
    clean_cat = (category or "life").strip().lower()
    clean_cat = clean_cat if clean_cat in VALID_OPEN_LOOP_CATEGORIES else "life"
    ref_utc, now_iso = _utc_now(now_utc), _iso_utc(_utc_now(now_utc))
    await expire_stale_open_loops(db, now_utc=ref_utc)
    open_rows = await (await db.execute("SELECT id, title, context_note FROM open_loops WHERE status = 'open' ORDER BY id DESC LIMIT 40")).fetchall()
    for existing in open_rows:
        if _titles_similar(clean_title, str(existing["title"])):
            await db.execute("UPDATE open_loops SET context_note = ?, updated_at = ? WHERE id = ?", (clean_note or str(existing["context_note"] or ""), now_iso, int(existing["id"])))
            await db.commit()
            return await _fetch_loop_by_id(db, int(existing["id"]))

    follow_after = _iso_utc(_add_natural_offset(ref_utc, clean_title, follow_up_after_hours))
    expires_iso = _iso_utc(ref_utc + timedelta(days=max(1, int(expires_in_days))))
    ins = await db.execute(
        "INSERT INTO open_loops (title, context_note, category, status, follow_up_after, expires_at, "
        "origin_persona_id, follow_up_count, last_followed_up_at, resolution_note, created_at, updated_at) "
        "VALUES (?, ?, ?, 'open', ?, ?, ?, 0, NULL, '', ?, ?)",
        (clean_title, clean_note, clean_cat, follow_after, expires_iso, origin_persona_id, now_iso, now_iso),
    )
    await db.commit()
    return await _fetch_loop_by_id(db, int(ins.lastrowid or 1))


async def list_open_loops(
    db: aiosqlite.Connection,
    *,
    status: str | None = "active",
    limit: int = 20,
    now_utc: datetime | None = None,
) -> list[dict[str, Any]]:
    """List open loops (lazily expiring stale entries). status='active' returns open+followed_up."""
    await expire_stale_open_loops(db, now_utc=now_utc)
    cap, st = max(1, min(100, int(limit))), (status or "").strip().lower()
    if st == "active":
        sql = f"{_SELECT_LOOP} WHERE o.status IN ('open', 'followed_up') ORDER BY CASE WHEN o.status = 'open' THEN 0 ELSE 1 END, o.follow_up_after ASC, o.id DESC LIMIT ?"
        params: tuple[Any, ...] = (cap,)
    elif st in ("", "all"):
        sql, params = f"{_SELECT_LOOP} ORDER BY o.updated_at DESC, o.id DESC LIMIT ?", (cap,)
    else:
        sql, params = f"{_SELECT_LOOP} WHERE o.status = ? ORDER BY o.follow_up_after ASC, o.id DESC LIMIT ?", (st, cap)
    return [_row_to_dict(r) for r in await (await db.execute(sql, params)).fetchall()]


async def list_mature_open_loops(
    db: aiosqlite.Connection,
    *,
    now_utc: datetime | None = None,
    limit: int = 2,
) -> list[dict[str, Any]]:
    """Return open loops eligible for gentle follow-up (follow_up_count < 2, mature, unexpired)."""
    ref_utc = _utc_now(now_utc)
    now_iso = _iso_utc(ref_utc)
    await expire_stale_open_loops(db, now_utc=ref_utc)
    rows = await (
        await db.execute(
            f"{_SELECT_LOOP} WHERE o.status = 'open' AND o.follow_up_count < 2 "
            "AND o.follow_up_after <= ? AND o.expires_at > ? ORDER BY o.follow_up_after ASC, o.id ASC LIMIT ?",
            (now_iso, now_iso, max(1, min(10, int(limit)))),
        )
    ).fetchall()
    return [_row_to_dict(r) for r in rows]


async def mark_open_loop_followed_up(
    db: aiosqlite.Connection,
    loop_id: int,
    *,
    next_delay_hours: int = 24,
    now_utc: datetime | None = None,
) -> dict[str, Any] | None:
    """Increment follow_up_count; cap at 2 -> followed_up, else delay next follow_up_after."""
    row = await (await db.execute("SELECT * FROM open_loops WHERE id = ?", (loop_id,))).fetchone()
    if not row:
        return None
    ref_utc = _utc_now(now_utc)
    now_iso = _iso_utc(ref_utc)
    new_count = int(row["follow_up_count"] or 0) + 1
    new_status = "followed_up" if new_count >= 2 else str(row["status"])
    next_after = str(row["follow_up_after"]) if new_count >= 2 else _iso_utc(_add_natural_offset(ref_utc, f"{row['title']}:{new_count}", next_delay_hours))
    await db.execute(
        "UPDATE open_loops SET follow_up_count = ?, status = ?, last_followed_up_at = ?, "
        "follow_up_after = ?, updated_at = ? WHERE id = ?",
        (new_count, new_status, now_iso, next_after, now_iso, loop_id),
    )
    await db.commit()
    return await _fetch_loop_by_id(db, loop_id)


async def resolve_open_loop(
    db: aiosqlite.Connection,
    loop_id: int,
    resolution_note: str = "",
    *,
    now_utc: datetime | None = None,
) -> dict[str, Any] | None:
    """Mark an open loop as resolved with an optional concise note."""
    cur = await db.execute(
        "UPDATE open_loops SET status = 'resolved', resolution_note = ?, updated_at = ? WHERE id = ?",
        ((resolution_note or "").strip()[:180], _iso_utc(_utc_now(now_utc)), loop_id),
    )
    if not cur.rowcount:
        return None
    await db.commit()
    return await _fetch_loop_by_id(db, loop_id)


async def delete_open_loop(db: aiosqlite.Connection, loop_id: int) -> bool:
    """Permanently delete an open loop by ID."""
    cur = await db.execute("DELETE FROM open_loops WHERE id = ?", (loop_id,))
    await db.commit()
    return bool(cur.rowcount and cur.rowcount > 0)
