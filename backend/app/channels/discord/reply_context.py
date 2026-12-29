"""Discord message reference parser for unified [引用回覆 ...] prompt prefixes."""

import logging
from datetime import UTC, datetime
from typing import Any

import aiosqlite

from app.agent.persona import get_active_persona_row, get_local_now
from app.agent.reply_context import (
    format_reply_prefix,
    resolve_user_timezone,
    sanitize_reply_snippet,
)
from app.channels.discord.reactions import lookup_message_reply_meta

logger = logging.getLogger("channels.discord.reply_context")


async def _resolve_referenced_message(message: Any) -> Any | None:
    """Safely read message.reference.resolved or fall back to channel.fetch_message."""
    ref = getattr(message, "reference", None)
    ref_msg_id = getattr(ref, "message_id", None) if ref is not None else None
    if not ref_msg_id:
        return None
    resolved = getattr(ref, "resolved", None)
    if (
        resolved is not None
        and type(resolved).__name__ != "DeletedReferencedMessage"
        and hasattr(resolved, "content")
        and hasattr(resolved, "author")
    ):
        return resolved
    channel = getattr(message, "channel", None)
    fetch_fn = getattr(channel, "fetch_message", None)
    if not callable(fetch_fn):
        return None
    try:
        return await fetch_fn(ref_msg_id)
    except Exception as exc:  # noqa: BLE001 — lazy discord.NotFound/Forbidden guard
        logger.debug("Unable to fetch referenced Discord message %s: %s", ref_msg_id, exc)
        return None


async def _resolve_bot_speaker_name(db: aiosqlite.Connection, persona_id: int | None) -> str:
    """Resolve persona display name by cached persona_id or active persona fallback."""
    if persona_id is not None:
        try:
            row = await (await db.execute("SELECT name FROM personas WHERE id = ?", (persona_id,))).fetchone()
            if row and str(row["name"] or "").strip():
                return str(row["name"]).strip()
        except aiosqlite.Error:
            pass
    active = await get_active_persona_row(db)
    if active and str(active.get("name") or "").strip():
        return str(active["name"]).strip()
    return "夥伴"


def _extract_media_fallback(ref_msg: Any, cached_snippet: str) -> str:
    """Build fallback snippet when referenced Discord message has no text."""
    atts = list(getattr(ref_msg, "attachments", None) or [])
    if atts:
        return f"[附件：{len(atts)} 個檔案]"
    stickers = list(getattr(ref_msg, "stickers", None) or [])
    if stickers:
        st_name = str(getattr(stickers[0], "name", "") or "貼圖").strip()
        return f"[貼圖：{st_name}]"
    return sanitize_reply_snippet(cached_snippet)


async def extract_discord_reply_prefix(
    db: aiosqlite.Connection,
    message: Any,
    bot_user_id: int | None,
) -> str | None:
    """Resolve a Discord reply target into the unified [引用回覆 ...] prefix, or None."""
    try:
        ref_msg = await _resolve_referenced_message(message)
        if ref_msg is None:
            return None

        ref_msg_id = getattr(ref_msg, "id", None) or getattr(getattr(message, "reference", None), "message_id", None)
        meta = lookup_message_reply_meta(ref_msg_id) if ref_msg_id is not None else None

        ref_author = getattr(ref_msg, "author", None)
        ref_author_id = getattr(ref_author, "id", None)
        msg_author_id = getattr(getattr(message, "author", None), "id", None)

        if ref_author_id is not None and ref_author_id == msg_author_id:
            speaker = "你的先前訊息"
        elif bot_user_id is not None and ref_author_id == bot_user_id:
            cached_pid = meta.get("persona_id") if meta else None
            speaker = await _resolve_bot_speaker_name(db, cached_pid)
        else:
            speaker = (
                str(getattr(ref_author, "display_name", "") or getattr(ref_author, "name", "") or "對方").strip()
            )

        time_str = ""
        created_at = getattr(ref_msg, "created_at", None)
        if isinstance(created_at, datetime):
            dt_utc = created_at.replace(tzinfo=UTC) if created_at.tzinfo is None else created_at.astimezone(UTC)
            tz_name = await resolve_user_timezone(db)
            time_str = get_local_now(tz_name, now_utc=dt_utc)[0].strftime("%H:%M")

        raw_text = str(getattr(ref_msg, "content", "") or "")
        cached_snip = str(meta.get("snippet") or "") if meta else ""
        snippet = sanitize_reply_snippet(raw_text) or _extract_media_fallback(ref_msg, cached_snip)
        if not snippet:
            return None

        notif_id = meta.get("notification_id") if meta else None
        return format_reply_prefix(
            speaker=speaker,
            snippet=snippet,
            time_str=time_str,
            notification_id=notif_id,
        ) or None
    except Exception as exc:  # noqa: BLE001 — never disrupt Discord chat on reply parse error
        logger.debug("Failed to extract Discord reply prefix: %s", exc)
        return None
