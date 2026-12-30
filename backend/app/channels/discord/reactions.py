"""Discord message/notification caches (3-tuple with persona_id) and reaction signal handler."""

import logging
from collections import OrderedDict
from datetime import UTC, datetime
from typing import Any, Literal

import aiosqlite

from app.channels.discord.config import get_discord_runtime_config, is_user_allowed
from app.core.database import get_db_connection
from app.notifications.service import acknowledge_notification
from app.stickers.ema import update_ema_for_feedback

logger = logging.getLogger("channels.discord.reactions")

_CACHE_MAX = 500
_BOT_MESSAGE_CACHE: OrderedDict[str, tuple[int | None, str, int | None]] = OrderedDict()
_BOT_NOTIFICATION_IDS: OrderedDict[str, int] = OrderedDict()
_BOT_STICKER_MSG_IDS: OrderedDict[str, bool] = OrderedDict()
_NOTIFY_MESSAGE_CACHE: OrderedDict[str, tuple[int | None, str, int | None]] = OrderedDict()

_POSITIVE_EMOJIS = {
    "👍", "✅", "☑️", "☑", "✔️", "✔", "👌",
    "❤️", "❤", "🧡", "💛", "💚", "💙", "💜",
    "🎉", "💪", "🙏", "✨", "🔥",
}
_POSITIVE_NAME_TOKENS = ("thumbsup", "check", "done", "ok")
_NEGATIVE_EMOJIS = {"❌", "✖️", "✖", "👎", "🚫", "⏭️", "⏭", "💤"}
_STICKER_POSITIVE_EMOJIS = {"😂", "🤣", "👍", "❤️", "❤", "🔥", "✨", "👌"}
_STICKER_NEGATIVE_EMOJIS = {"👎", "❌", "✖️", "✖", "🚫", "💤"}


def record_bot_message(
    discord_message_id: str | int,
    assistant_msg_id: int | None,
    bubble_text: str,
    persona_id: int | None = None,
    notification_id: int | None = None,
    is_sticker: bool = False,
) -> None:
    """Cache mapping from Discord message ID -> (local assistant message_id, snippet[:120], persona_id)."""
    key = str(discord_message_id).strip()
    if not key:
        return
    _BOT_MESSAGE_CACHE[key] = (assistant_msg_id, (bubble_text or "").strip()[:120], persona_id)
    _BOT_MESSAGE_CACHE.move_to_end(key)
    if notification_id is not None:
        _BOT_NOTIFICATION_IDS[key] = notification_id
        _BOT_NOTIFICATION_IDS.move_to_end(key)
    else:
        _BOT_NOTIFICATION_IDS.pop(key, None)
    if is_sticker:
        _BOT_STICKER_MSG_IDS[key] = True
        _BOT_STICKER_MSG_IDS.move_to_end(key)
    else:
        _BOT_STICKER_MSG_IDS.pop(key, None)
    while len(_BOT_MESSAGE_CACHE) > _CACHE_MAX:
        evicted_key, _ = _BOT_MESSAGE_CACHE.popitem(last=False)
        _BOT_NOTIFICATION_IDS.pop(evicted_key, None)
        _BOT_STICKER_MSG_IDS.pop(evicted_key, None)
    while len(_BOT_NOTIFICATION_IDS) > _CACHE_MAX:
        _BOT_NOTIFICATION_IDS.popitem(last=False)
    while len(_BOT_STICKER_MSG_IDS) > _CACHE_MAX:
        _BOT_STICKER_MSG_IDS.popitem(last=False)


def is_bot_sticker_message(discord_message_id: str | int) -> bool:
    """Return True when the cached Discord bot message is a sent reply sticker."""
    return bool(_BOT_STICKER_MSG_IDS.get(str(discord_message_id).strip(), False))


def classify_sticker_reaction(emoji: Any) -> bool | None:
    """Classify emoji reaction on a bot sticker into positive (True), negative (False), or None."""
    raw_str = str(emoji or "").strip()
    if not raw_str:
        return None
    stripped = raw_str.replace("\ufe0f", "")
    if raw_str in _STICKER_POSITIVE_EMOJIS or stripped in _STICKER_POSITIVE_EMOJIS:
        return True
    if raw_str in _STICKER_NEGATIVE_EMOJIS or stripped in _STICKER_NEGATIVE_EMOJIS:
        return False
    return None


def lookup_bot_message(discord_message_id: str | int) -> tuple[int | None, str] | None:
    """Look up cached (local_msg_id, snippet) for a Discord message ID (backward compatible 2-tuple)."""
    entry = _BOT_MESSAGE_CACHE.get(str(discord_message_id).strip())
    return (entry[0], entry[1]) if entry is not None else None


def lookup_bot_message_full(
    discord_message_id: str | int,
) -> tuple[int | None, str, int | None] | None:
    """Look up full cached 3-tuple (local_msg_id, snippet, persona_id) for a Discord message ID."""
    return _BOT_MESSAGE_CACHE.get(str(discord_message_id).strip())


def record_notify_message(
    discord_message_id: str | int,
    notification_id: int | None,
    rule_name: str,
    persona_id: int | None = None,
) -> None:
    """Cache mapping from #notify Discord message ID -> (notification_id, rule_name[:120], persona_id)."""
    key = str(discord_message_id).strip()
    if not key:
        return
    _NOTIFY_MESSAGE_CACHE[key] = (notification_id, (rule_name or "").strip()[:120], persona_id)
    _NOTIFY_MESSAGE_CACHE.move_to_end(key)
    while len(_NOTIFY_MESSAGE_CACHE) > _CACHE_MAX:
        _NOTIFY_MESSAGE_CACHE.popitem(last=False)


def lookup_notify_message(discord_message_id: str | int) -> tuple[int | None, str] | None:
    """Look up cached (notification_id, rule_name) for a Discord #notify message ID (2-tuple)."""
    entry = _NOTIFY_MESSAGE_CACHE.get(str(discord_message_id).strip())
    return (entry[0], entry[1]) if entry is not None else None


def lookup_notify_message_full(
    discord_message_id: str | int,
) -> tuple[int | None, str, int | None] | None:
    """Look up full cached 3-tuple (notification_id, rule_name, persona_id) for a #notify message ID."""
    return _NOTIFY_MESSAGE_CACHE.get(str(discord_message_id).strip())


def lookup_message_reply_meta(discord_message_id: str | int) -> dict[str, Any] | None:
    """Read-only combined reply metadata (local_msg_id, snippet, persona_id, notification_id)."""
    key = str(discord_message_id).strip()
    if not key:
        return None
    bot_entry = _BOT_MESSAGE_CACHE.get(key)
    notify_entry = _NOTIFY_MESSAGE_CACHE.get(key)
    if bot_entry is None and notify_entry is None:
        return None
    bot_notif_id = _BOT_NOTIFICATION_IDS.get(key) if bot_entry is not None else None
    notif_id = notify_entry[0] if (notify_entry and notify_entry[0] is not None) else bot_notif_id
    persona_id = (
        bot_entry[2]
        if (bot_entry and bot_entry[2] is not None)
        else (notify_entry[2] if notify_entry else None)
    )
    snippet = (bot_entry[1] if bot_entry and bot_entry[1] else "") or (notify_entry[1] if notify_entry else "")
    return {
        "local_msg_id": bot_entry[0] if bot_entry is not None else None,
        "snippet": snippet,
        "persona_id": persona_id,
        "notification_id": notif_id,
    }


def classify_reaction_ack_status(emoji: Any) -> Literal["done", "dismissed"] | None:
    """Classify a Discord emoji reaction into notification ack status ('done'/'dismissed') or None."""
    raw_str = str(emoji or "").strip()
    if not raw_str:
        return None
    stripped = raw_str.replace("\ufe0f", "")
    if raw_str in _POSITIVE_EMOJIS or stripped in _POSITIVE_EMOJIS:
        return "done"
    if raw_str in _NEGATIVE_EMOJIS or stripped in _NEGATIVE_EMOJIS:
        return "dismissed"
    name = str(getattr(emoji, "name", "") or raw_str).strip().lower()
    if name in _POSITIVE_EMOJIS or name.replace("\ufe0f", "") in _POSITIVE_EMOJIS:
        return "done"
    if name in _NEGATIVE_EMOJIS or name.replace("\ufe0f", "") in _NEGATIVE_EMOJIS:
        return "dismissed"
    if any(tok in name for tok in _POSITIVE_NAME_TOKENS):
        return "done"
    return None


async def _resolve_reaction_persona_id(
    db: aiosqlite.Connection,
    cached_persona_id: int | None,
    local_msg_id: int | None,
) -> int | None:
    """Resolve persona_id via cache -> DB message conversation lookup -> active persona fallback."""
    if cached_persona_id is not None:
        return cached_persona_id
    if local_msg_id is not None:
        row = await (
            await db.execute(
                """
                SELECT c.persona_id
                FROM messages m
                JOIN conversations c ON c.id = m.conversation_id
                WHERE m.id = ?
                """,
                (local_msg_id,),
            )
        ).fetchone()
        if row and row["persona_id"] is not None:
            return int(row["persona_id"])
    p_row = await (
        await db.execute("SELECT id FROM personas WHERE is_active = 1 ORDER BY id ASC LIMIT 1")
    ).fetchone()
    return int(p_row["id"]) if p_row else None


async def handle_discord_raw_reaction_add(client: Any, payload: Any) -> bool:
    """Record allowlisted Discord emoji reactions with persona_id and auto-ack #notify alerts."""
    try:
        if not getattr(client, "user", None):
            return False
        user_id = getattr(payload, "user_id", None)
        if user_id is None or user_id == client.user.id:
            return False

        msg_id_str = str(getattr(payload, "message_id", "")).strip()
        if not msg_id_str:
            return False

        notify_cached = lookup_notify_message_full(msg_id_str)
        bot_cached = lookup_bot_message_full(msg_id_str)
        author_id = getattr(payload, "message_author_id", None)
        if notify_cached is None and bot_cached is None and author_id != client.user.id:
            return False

        emoji_obj = getattr(payload, "emoji", "")
        emoji_val = str(emoji_obj or "").strip()
        if not emoji_val:
            return False

        async with get_db_connection() as db:
            cfg = await get_discord_runtime_config(db)
            if not is_user_allowed(user_id, cfg.allowed_user_id):
                return False

            cached_pid: int | None = None
            if notify_cached is not None:
                notif_id, rule_name, notif_pid = notify_cached
                ack_status = classify_reaction_ack_status(emoji_obj)
                if notif_id is not None and ack_status is not None:
                    await acknowledge_notification(db, notif_id, ack_status, channel="discord")
                local_msg_id = bot_cached[0] if bot_cached is not None else None
                snippet = rule_name or (bot_cached[1] if bot_cached is not None else "")
                cached_pid = notif_pid if notif_pid is not None else (bot_cached[2] if bot_cached else None)
            else:
                local_msg_id = bot_cached[0] if bot_cached is not None else None
                snippet = bot_cached[1] if bot_cached is not None else ""
                cached_pid = bot_cached[2] if bot_cached is not None else None

            if is_bot_sticker_message(msg_id_str):
                sticker_fb = classify_sticker_reaction(emoji_obj)
                if sticker_fb is not None:
                    await update_ema_for_feedback(db, positive=sticker_fb)

            resolved_pid = await _resolve_reaction_persona_id(db, cached_pid, local_msg_id)
            now_iso = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            await db.execute(
                """
                INSERT INTO interaction_signals (
                    signal_type, message_id, discord_message_id, persona_id,
                    signal_value, context_snippet, processed, created_at
                )
                VALUES ('discord_reaction', ?, ?, ?, ?, ?, 0, ?)
                """,
                (local_msg_id, msg_id_str, resolved_pid, emoji_val, snippet, now_iso),
            )
            await db.commit()
        return True
    except (aiosqlite.Error, OSError, ValueError, AttributeError) as exc:
        logger.warning("Failed to record Discord reaction signal: %s", exc)
        return False


__all__ = [
    "_BOT_MESSAGE_CACHE",
    "_BOT_STICKER_MSG_IDS",
    "_NOTIFY_MESSAGE_CACHE",
    "classify_reaction_ack_status",
    "classify_sticker_reaction",
    "handle_discord_raw_reaction_add",
    "is_bot_sticker_message",
    "lookup_bot_message",
    "lookup_message_reply_meta",
    "lookup_notify_message",
    "record_bot_message",
    "record_notify_message",
]
