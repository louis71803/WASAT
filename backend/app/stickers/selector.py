"""Sticker selection engine (local scoring + optional online GIF) and message persistence."""

from __future__ import annotations

import random
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import aiosqlite

from app.stickers.catalog import (
    list_stickers,
    resolve_sticker_disk_path,
    sync_static_sticker_dirs,
)
from app.stickers.config import StickerRuntimeConfig, get_sticker_config
from app.stickers.ema import (
    compute_sticker_policy,
    reset_turns_since_last,
    should_suppress_sticker,
)
from app.stickers.online_gif import search_online_gif
from app.stickers.schemas import StickerAssetItem, StickerPayload

RECENT_REPEAT_PENALTY_MINUTES = 30
_EXPRESSION_TO_QUERY: dict[str, str] = {
    "laugh": "laughing funny",
    "happy": "happy smile",
    "unimpressed": "unimpressed cat",
    "tsundere": "blushing anime",
    "surprised": "shocked surprised",
    "yummy": "yummy food",
    "shy": "shy blush",
    "caring": "hug pat",
    "panic": "panic sweat",
    "smug": "smug grin",
    "playful": "playful wink",
}

__all__ = [
    "attach_sticker_to_message",
    "get_stickers_by_message_ids",
    "search_online_gif",
    "select_reply_sticker",
]


def _is_used_recently(last_used_at: str | None, now_utc: datetime) -> bool:
    if not last_used_at:
        return False
    try:
        dt = datetime.fromisoformat(last_used_at)
        dt = dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
        return (now_utc - dt) < timedelta(minutes=RECENT_REPEAT_PENALTY_MINUTES)
    except ValueError:
        return False


def _score_local_sticker(
    item: StickerAssetItem,
    *,
    haystack_lower: str,
    expression_lower: str,
    now_utc: datetime,
) -> int:
    score = 0
    if expression_lower and expression_lower in {m.lower() for m in item.moods}:
        score += 4
    for tag in item.tags:
        tok = tag.strip().lower()
        if tok and tok in haystack_lower:
            score += 3
    if _is_used_recently(item.last_used_at, now_utc):
        score -= 5
    return score


def _item_to_payload(item: StickerAssetItem) -> StickerPayload:
    disk_path = resolve_sticker_disk_path(item.source, item.storage_path)
    return StickerPayload(
        sticker_id=item.id,
        source=item.source,
        title=item.tags[0] if item.tags else item.filename,
        url=item.url,
        mime_type=item.mime_type,
        local_path=str(disk_path) if disk_path is not None else None,
    )


async def select_reply_sticker(
    db: aiosqlite.Connection,
    *,
    user_text: str,
    assistant_reply: str,
    avatar_expression: str | None,
    user_mood_energy: str,
    used_tool_names: list[str],
    explicit_request: bool = False,
    user_sent_meme: bool = False,
    rng: Callable[[], float] | None = None,
) -> StickerPayload | None:
    """Select an optional reply sticker from local catalog first, then optional online GIF."""
    cfg = await get_sticker_config(db, include_secret=True)
    assert isinstance(cfg, StickerRuntimeConfig)
    if not cfg.enabled or cfg.frequency_mode == "off":
        return None
    if should_suppress_sticker(
        user_mood_energy=user_mood_energy,
        used_tool_names=used_tool_names,
        explicit_request=explicit_request,
    ):
        return None

    min_cooldown, base_prob = compute_sticker_policy(cfg.frequency_mode, cfg.user_ema)
    if not explicit_request:
        if cfg.frequency_mode == "on_demand" or cfg.turns_since_last < min_cooldown:
            return None
        prob = min(0.95, base_prob + (0.25 if user_sent_meme else 0.0))
        roll = (rng or random.random)()
        if roll >= prob:
            return None

    await sync_static_sticker_dirs(db)
    candidates = await list_stickers(db, enabled_only=True)
    now_utc = datetime.now(UTC)
    expr = (avatar_expression or "").strip().lower()
    haystack = f"{user_text or ''} {assistant_reply or ''}".lower()

    best_item: StickerAssetItem | None = None
    best_score = -999
    if candidates:
        scored = [
            (_score_local_sticker(c, haystack_lower=haystack, expression_lower=expr, now_utc=now_utc), c)
            for c in candidates
        ]
        scored.sort(key=lambda pair: (pair[0], -pair[1].use_count, pair[1].id), reverse=True)
        top_score, top_item = scored[0]
        if top_score > 0 or (explicit_request and top_score >= -5) or (user_sent_meme and top_score >= 0):
            best_item = top_item
            best_score = top_score

    chosen: StickerPayload | None = None
    if best_item is not None and (best_score > 0 or explicit_request or user_sent_meme):
        chosen = _item_to_payload(best_item)
        now_iso = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
        await db.execute(
            "UPDATE sticker_assets SET use_count = use_count + 1, last_used_at = ? WHERE id = ?",
            (now_iso, best_item.id),
        )
        await db.commit()
    elif cfg.online_provider in ("giphy", "klipy") and cfg.online_api_key:
        q = _EXPRESSION_TO_QUERY.get(expr) or (user_text.strip()[:40] if explicit_request else expr or "reaction")
        chosen = await search_online_gif(db, q)

    if chosen is not None:
        await reset_turns_since_last(db)
    return chosen


async def attach_sticker_to_message(
    db: aiosqlite.Connection,
    message_id: int,
    sticker: StickerPayload,
) -> None:
    """Persist the chosen reply sticker on an assistant message (max 1 per message)."""
    now_iso = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    await db.execute(
        """
        INSERT INTO message_sticker_refs (
            message_id, sticker_id, source, title, url, mime_type, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(message_id) DO UPDATE SET
            sticker_id = excluded.sticker_id,
            source = excluded.source,
            title = excluded.title,
            url = excluded.url,
            mime_type = excluded.mime_type
        """,
        (message_id, sticker.sticker_id, sticker.source, sticker.title, sticker.url, sticker.mime_type, now_iso),
    )
    await db.commit()


async def get_stickers_by_message_ids(
    db: aiosqlite.Connection,
    message_ids: list[int],
) -> dict[int, StickerPayload]:
    """Batch-load reply stickers keyed by assistant message_id (single SQL query, zero N+1)."""
    unique_ids = [int(mid) for mid in dict.fromkeys(message_ids) if mid]
    if not unique_ids:
        return {}
    ph = ", ".join("?" for _ in unique_ids)
    try:
        rows = await (
            await db.execute(f"SELECT * FROM message_sticker_refs WHERE message_id IN ({ph})", unique_ids)
        ).fetchall()
    except aiosqlite.OperationalError:
        return {}
    result: dict[int, StickerPayload] = {}
    for row in rows:
        result[int(row["message_id"])] = StickerPayload(
            sticker_id=int(row["sticker_id"]) if row["sticker_id"] is not None else None,
            source=str(row["source"]),
            title=str(row["title"] or ""),
            url=str(row["url"]),
            mime_type=str(row["mime_type"] or "image/webp"),
        )
    return result
