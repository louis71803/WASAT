"""Discord proactive #notify single-line dispatch, #chat bubble push, and reaction ack caches."""

import asyncio
import importlib
import logging
from collections import OrderedDict
from typing import Any, Literal

import aiosqlite

from app.agent.attachments import resolve_attachment_disk_path
from app.agent.bubbles import split_into_bubbles
from app.agent.schemas import AttachmentSummary
from app.channels.discord.config import (
    DiscordRuntimeConfig,
    get_discord_runtime_config,
    parse_allowed_user_ids,
)
from app.core.events import ProactiveMessageEvent

logger = logging.getLogger("channels.discord.notify")

_CACHE_MAX = 500
_BOT_MESSAGE_CACHE: OrderedDict[str, tuple[int | None, str]] = OrderedDict()
_NOTIFY_MESSAGE_CACHE: OrderedDict[str, tuple[int | None, str]] = OrderedDict()

_POSITIVE_EMOJIS = {
    "👍", "✅", "☑️", "☑", "✔️", "✔", "👌",
    "❤️", "❤", "🧡", "💛", "💚", "💙", "💜",
    "🎉", "💪", "🙏", "✨", "🔥",
}
_POSITIVE_NAME_TOKENS = ("thumbsup", "check", "done", "ok")
_NEGATIVE_EMOJIS = {"❌", "✖️", "✖", "👎", "🚫", "⏭️", "⏭", "💤"}


def record_bot_message(
    discord_message_id: str | int,
    assistant_msg_id: int | None,
    bubble_text: str,
) -> None:
    """Cache mapping from Discord sent message ID -> (local assistant message_id, snippet[:120])."""
    key = str(discord_message_id).strip()
    if not key:
        return
    _BOT_MESSAGE_CACHE[key] = (assistant_msg_id, (bubble_text or "").strip()[:120])
    _BOT_MESSAGE_CACHE.move_to_end(key)
    while len(_BOT_MESSAGE_CACHE) > _CACHE_MAX:
        _BOT_MESSAGE_CACHE.popitem(last=False)


def lookup_bot_message(discord_message_id: str | int) -> tuple[int | None, str] | None:
    """Look up cached local message metadata for a Discord message ID."""
    return _BOT_MESSAGE_CACHE.get(str(discord_message_id).strip())


def record_notify_message(
    discord_message_id: str | int,
    notification_id: int | None,
    rule_name: str,
) -> None:
    """Cache mapping from #notify Discord message ID -> (notification_id, rule_name[:120])."""
    key = str(discord_message_id).strip()
    if not key:
        return
    _NOTIFY_MESSAGE_CACHE[key] = (notification_id, (rule_name or "").strip()[:120])
    _NOTIFY_MESSAGE_CACHE.move_to_end(key)
    while len(_NOTIFY_MESSAGE_CACHE) > _CACHE_MAX:
        _NOTIFY_MESSAGE_CACHE.popitem(last=False)


def lookup_notify_message(discord_message_id: str | int) -> tuple[int | None, str] | None:
    """Look up cached notification metadata for a Discord #notify message ID."""
    return _NOTIFY_MESSAGE_CACHE.get(str(discord_message_id).strip())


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


def split_message_content(text: str, limit: int = 1950) -> list[str]:
    """Split long replies into chunks <= 2000 chars to satisfy Discord message length limits."""
    cleaned = text.strip()
    if not cleaned:
        return ["（無回覆內容）"]
    if len(cleaned) <= limit:
        return [cleaned]
    chunks: list[str] = []
    cur = ""
    for ln in cleaned.split("\n"):
        candidate = f"{cur}\n{ln}" if cur else ln
        if len(candidate) <= limit:
            cur = candidate
        else:
            if cur:
                chunks.append(cur)
            while len(ln) > limit:
                chunks.append(ln[:limit])
                ln = ln[limit:]
            cur = ln
    if cur:
        chunks.append(cur)
    return chunks


async def resolve_discord_channel(client: Any, channel_id_str: str) -> Any | None:
    """Resolve a Discord channel by numeric ID using cache first, then fetch_channel."""
    clean_id = channel_id_str.strip()
    if not clean_id or not clean_id.isdigit():
        return None
    target = client.get_channel(int(clean_id))
    if target is not None:
        return target
    try:
        return await client.fetch_channel(int(clean_id))
    except Exception as exc:  # noqa: BLE001 — lazy discord.DiscordException guard
        try:
            discord = importlib.import_module("discord")
            if isinstance(exc, (discord.DiscordException, OSError, ValueError)):
                logger.warning("Failed to fetch Discord channel %s: %s", clean_id, exc)
                return None
        except ImportError:
            pass
        logger.warning("Unexpected error resolving Discord channel %s: %s", clean_id, exc)
        return None


async def resolve_fallback_dm(client: Any, cfg: DiscordRuntimeConfig) -> Any | None:
    """Resolve DM channel for the first allowlisted user when no channel ID is configured."""
    uids = parse_allowed_user_ids(cfg.allowed_user_id)
    if not uids:
        return None
    first_uid = min(uids)
    try:
        user_obj = client.get_user(first_uid) or await client.fetch_user(first_uid)
        return user_obj.dm_channel or await user_obj.create_dm()
    except Exception as exc:  # noqa: BLE001 — lazy discord.DiscordException guard
        logger.warning("Failed to open DM with Discord user %s: %s", first_uid, exc)
        return None


async def _is_bubble_split_enabled(db: aiosqlite.Connection) -> bool:
    row = await (
        await db.execute("SELECT value FROM app_settings WHERE key = 'chat_bubble_split_enabled'")
    ).fetchone()
    if row is None:
        return True
    return str(row["value"]).strip().lower() not in ("0", "false", "no", "off")


async def _safe_send(channel: Any, text: str) -> Any | None:
    """Send a Discord message safely without propagating network/permission exceptions."""
    try:
        return await channel.send(text)
    except Exception as exc:  # noqa: BLE001 — lazy discord.DiscordException guard
        logger.warning("Failed sending Discord message to channel %s: %s", getattr(channel, "id", "?"), exc)
        return None


async def _send_chat_bubbles(
    chat_ch: Any,
    content: str,
    *,
    bubble_enabled: bool,
    assistant_msg_id: int | None,
) -> None:
    """Send persona proactive dialogue as chat bubbles to #chat and cache message IDs."""
    bubbles = split_into_bubbles(content, enabled=bubble_enabled) or [content.strip()]
    for b_idx, bubble in enumerate(bubbles):
        if not bubble:
            continue
        if b_idx > 0:
            typing_fn = getattr(chat_ch, "typing", None)
            ctx = typing_fn() if callable(typing_fn) else None
            delay = min(1.0, max(0.3, len(bubble) * 0.02))
            if ctx is not None and hasattr(ctx, "__aenter__"):
                async with ctx:
                    await asyncio.sleep(delay)
        for chunk in split_message_content(bubble):
            sent = await _safe_send(chat_ch, chunk)
            sent_id = getattr(sent, "id", None) if sent is not None else None
            if sent_id is not None:
                record_bot_message(sent_id, assistant_msg_id, chunk)


async def dispatch_proactive_to_discord(
    client: Any,
    db: aiosqlite.Connection,
    event: ProactiveMessageEvent,
) -> tuple[bool, str]:
    """Dispatch ProactiveMessageEvent with strict #notify single-line and #chat bubble split."""
    cfg = await get_discord_runtime_config(db)
    notify_id = cfg.notify_channel_id.strip()
    chat_id = cfg.chat_channel_id.strip()
    has_dedicated_notify = bool(notify_id and notify_id.isdigit() and notify_id != chat_id)
    single_line = f"✨ **{event.rule_name.strip() or '提醒'}**"
    allow_chat_push = bool(getattr(event, "chat_push", True))

    if has_dedicated_notify:
        notify_ch = await resolve_discord_channel(client, notify_id)
        if notify_ch is not None:
            sent_notify = await _safe_send(notify_ch, single_line)
            sent_nid = getattr(sent_notify, "id", None) if sent_notify is not None else None
            if sent_nid is not None:
                record_notify_message(sent_nid, event.notification_id, event.rule_name)

        if allow_chat_push and chat_id and chat_id.isdigit() and chat_id != notify_id and event.content.strip():
            chat_ch = await resolve_discord_channel(client, chat_id)
            if chat_ch is not None:
                bubble_on = await _is_bubble_split_enabled(db)
                await _send_chat_bubbles(
                    chat_ch, event.content, bubble_enabled=bubble_on, assistant_msg_id=event.message_id
                )
        if notify_ch is not None:
            return True, str(getattr(notify_ch, "name", getattr(notify_ch, "id", notify_id)))
        return False, "無法取得指定的 Discord 通知頻道。"

    # Fallback: single-channel mode (notify == chat) or DM-only mode
    target = (
        await resolve_discord_channel(client, notify_id or chat_id)
        if (notify_id or chat_id)
        else await resolve_fallback_dm(client, cfg)
    )
    if target is None:
        return False, "找不到可用的推播目標（未設定有效 Notify Channel ID 或 Allowed User ID）。"

    body = f"{single_line}\n{event.content.strip()}" if (allow_chat_push and event.content.strip()) else single_line
    for idx, chunk in enumerate(split_message_content(body)):
        sent = await _safe_send(target, chunk)
        sent_id = getattr(sent, "id", None) if sent is not None else None
        if sent_id is not None:
            if idx == 0:
                record_notify_message(sent_id, event.notification_id, event.rule_name)
            record_bot_message(sent_id, event.message_id, chunk)
    return True, str(getattr(target, "name", getattr(target, "id", "DM")))


MAX_DISCORD_UPLOAD_BYTES = 8 * 1024 * 1024


async def send_shared_attachments_to_channel(
    channel: Any,
    attachments: list[AttachmentSummary],
) -> int:
    """Send assistant-shared local attachments (<= 8 MB, inside data/attachments/) via discord.File."""
    if not attachments:
        return 0
    try:
        discord = importlib.import_module("discord")
    except ImportError:
        logger.warning("discord.py unavailable; skipping shared attachment delivery.")
        return 0

    sent_count = 0
    for att in attachments:
        try:
            if att.file_deleted_at or not att.storage_path:
                continue
            abs_path = resolve_attachment_disk_path(att.storage_path)
            if not abs_path.exists() or not abs_path.is_file():
                continue
            if abs_path.stat().st_size > MAX_DISCORD_UPLOAD_BYTES:
                logger.warning("Skipped Discord attachment %s: exceeds 8 MB limit.", att.filename)
                continue
            await channel.send(file=discord.File(str(abs_path), filename=att.filename))
            sent_count += 1
        except Exception as exc:  # noqa: BLE001 — isolate single-file Discord send errors
            logger.warning("Failed sending shared attachment %s to Discord: %s", att.filename, exc)
    return sent_count
