"""Discord incoming message handler: #notify silence, shared daily thread, bubbles, and draft routing."""

import asyncio
import importlib
import logging
from collections import OrderedDict
from datetime import UTC, datetime
from typing import Any

import aiosqlite

from app.agent.daily_rotation import get_active_daily_conversation
from app.agent.loop import run_agent_chat_sync
from app.channels.discord.config import (
    DiscordRuntimeConfig,
    get_discord_runtime_config,
    is_user_allowed,
)
from app.channels.discord.views import build_draft_embed, create_draft_confirm_view
from app.core.database import get_db_connection
from app.core.events import UserRepliedEvent, event_bus

logger = logging.getLogger("channels.discord.messages")

_BOT_CACHE_MAX = 500
_BOT_MESSAGE_CACHE: OrderedDict[str, tuple[int | None, str]] = OrderedDict()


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
    while len(_BOT_MESSAGE_CACHE) > _BOT_CACHE_MAX:
        _BOT_MESSAGE_CACHE.popitem(last=False)


def lookup_bot_message(discord_message_id: str | int) -> tuple[int | None, str] | None:
    """Look up cached local message metadata for a Discord message ID."""
    return _BOT_MESSAGE_CACHE.get(str(discord_message_id).strip())


def split_message_content(text: str, limit: int = 1950) -> list[str]:
    """Split long agent replies into chunks <= 2000 chars to satisfy Discord message length limits."""
    cleaned = text.strip()
    if not cleaned:
        return ["（無回覆內容）"]
    if len(cleaned) <= limit:
        return [cleaned]
    chunks: list[str] = []
    lines = cleaned.split("\n")
    cur = ""
    for ln in lines:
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


def _is_dedicated_notify_channel(channel_id: str, cfg: DiscordRuntimeConfig) -> bool:
    """Return True when channel_id is an independent #notify channel distinct from #chat."""
    notify_id = cfg.notify_channel_id.strip()
    chat_id = cfg.chat_channel_id.strip()
    return bool(notify_id and channel_id == notify_id and notify_id != chat_id)


async def _resolve_dedicated_notify_channel(
    client: Any,
    cfg: DiscordRuntimeConfig,
    current_channel_id: str,
) -> Any | None:
    """Fetch dedicated #notify channel if configured and distinct from current_channel_id."""
    notify_id = cfg.notify_channel_id.strip()
    if not notify_id or not notify_id.isdigit() or notify_id == current_channel_id:
        return None
    target = client.get_channel(int(notify_id))
    if target is not None:
        return target
    try:
        return await client.fetch_channel(int(notify_id))
    except Exception as exc:  # noqa: BLE001 — lazy discord.DiscordException / network guard
        try:
            discord = importlib.import_module("discord")
            if isinstance(exc, (discord.DiscordException, OSError, ValueError)):
                logger.warning("Failed to fetch dedicated #notify channel %s: %s", notify_id, exc)
                return None
        except ImportError:
            pass
        logger.warning("Unexpected error resolving #notify channel %s: %s", notify_id, exc)
        return None


async def _send_bubbles_to_channel(
    message: Any,
    bubbles: list[str],
    *,
    attach_drafts_inline: list[dict[str, Any]] | None = None,
    assistant_msg_id: int | None = None,
) -> None:
    """Send chat bubbles sequentially with realistic typing delays and record sent message IDs."""
    valid_bubbles = [b.strip() for b in bubbles if b and b.strip()] or ["（無回覆內容）"]
    drafts = attach_drafts_inline or []

    for b_idx, bubble in enumerate(valid_bubbles):
        if b_idx > 0:
            delay = min(1.2, max(0.45, len(bubble) * 0.025))
            async with message.channel.typing():
                await asyncio.sleep(delay)

        chunks = split_message_content(bubble)
        is_last_bubble = b_idx == len(valid_bubbles) - 1
        for c_idx, chunk in enumerate(chunks):
            is_final_chunk = is_last_bubble and c_idx == len(chunks) - 1
            sent: Any = None
            if is_final_chunk and drafts:
                for d_idx, draft in enumerate(drafts):
                    embed = build_draft_embed(draft)
                    view = create_draft_confirm_view(draft)
                    if d_idx == 0:
                        if b_idx == 0 and c_idx == 0:
                            sent = await message.reply(chunk, embed=embed, view=view, mention_author=False)
                        else:
                            sent = await message.channel.send(chunk, embed=embed, view=view)
                    else:
                        await message.channel.send(embed=embed, view=view)
            elif b_idx == 0 and c_idx == 0:
                sent = await message.reply(chunk, mention_author=False)
            else:
                sent = await message.channel.send(chunk)

            sent_id = getattr(sent, "id", None)
            if sent_id is not None:
                record_bot_message(sent_id, assistant_msg_id, chunk)


async def handle_discord_message(client: Any, message: Any) -> None:
    """Route incoming Discord message with #notify silence, shared daily thread, and draft routing."""
    if not client.user or message.author.id == client.user.id:
        return

    async with get_db_connection() as db:
        cfg = await get_discord_runtime_config(db)

    if not is_user_allowed(message.author.id, cfg.allowed_user_id):
        return

    current_channel_id = str(getattr(message.channel, "id", ""))
    # Strict M13A rule: dedicated #notify channel NEVER triggers Agent replies
    if _is_dedicated_notify_channel(current_channel_id, cfg):
        return

    is_dm = bool(getattr(message.channel, "type", None) and str(message.channel.type) == "private")
    is_designated = bool(cfg.chat_channel_id and current_channel_id == cfg.chat_channel_id)
    is_mentioned = client.user in getattr(message, "mentions", [])

    if not (is_dm or is_designated or is_mentioned):
        return

    clean_text = str(message.content or "").replace(f"<@{client.user.id}>", "").strip()
    if not clean_text:
        return

    async with message.channel.typing(), get_db_connection() as db:
        daily_conv = await get_active_daily_conversation(db, create_if_missing=True)
        assert daily_conv is not None
        conv_id = daily_conv.id
        await event_bus.publish(UserRepliedEvent(channel="discord", conversation_id=conv_id))
        chat_resp = await run_agent_chat_sync(
            db,
            user_message=clean_text,
            conversation_id=conv_id,
            channel="discord",
        )

    bubbles = chat_resp.bubbles if chat_resp.bubbles else [chat_resp.reply]
    drafts = chat_resp.transaction_drafts or []
    asst_id = chat_resp.assistant_message_id

    if drafts:
        notify_target = await _resolve_dedicated_notify_channel(client, cfg, current_channel_id)
        if notify_target is not None:
            # Send natural text bubbles in #chat, move big DraftConfirmView cards to #notify
            await _send_bubbles_to_channel(
                message, bubbles, attach_drafts_inline=None, assistant_msg_id=asst_id
            )
            for draft in drafts:
                embed = build_draft_embed(draft)
                view = create_draft_confirm_view(draft)
                await notify_target.send(embed=embed, view=view)
            return

    # Fallback: no dedicated #notify channel (or same channel) -> send inline
    await _send_bubbles_to_channel(
        message, bubbles, attach_drafts_inline=drafts, assistant_msg_id=asst_id
    )


async def handle_discord_raw_reaction_add(client: Any, payload: Any) -> bool:
    """Persist allowlisted user emoji reactions on Bot messages into interaction_signals."""
    try:
        if not getattr(client, "user", None):
            return False
        user_id = getattr(payload, "user_id", None)
        if user_id is None or user_id == client.user.id:
            return False

        msg_id_str = str(getattr(payload, "message_id", "")).strip()
        if not msg_id_str:
            return False

        cached = lookup_bot_message(msg_id_str)
        author_id = getattr(payload, "message_author_id", None)
        if cached is None and author_id != client.user.id:
            return False

        emoji_val = str(getattr(payload, "emoji", "")).strip()
        if not emoji_val:
            return False

        async with get_db_connection() as db:
            cfg = await get_discord_runtime_config(db)
            if not is_user_allowed(user_id, cfg.allowed_user_id):
                return False
            local_msg_id, snippet = cached if cached is not None else (None, "")
            now_iso = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            await db.execute(
                """
                INSERT INTO interaction_signals (
                    signal_type, message_id, discord_message_id,
                    signal_value, context_snippet, processed, created_at
                )
                VALUES ('discord_reaction', ?, ?, ?, ?, 0, ?)
                """,
                (local_msg_id, msg_id_str, emoji_val, snippet, now_iso),
            )
            await db.commit()
        return True
    except (aiosqlite.Error, OSError, ValueError, AttributeError) as exc:
        logger.warning("Failed to record Discord reaction signal: %s", exc)
        return False
