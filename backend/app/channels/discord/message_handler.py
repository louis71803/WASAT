"""Discord incoming message handler: #notify silence, shared daily thread, bubbles, and draft routing."""

import asyncio
import logging
from datetime import UTC, datetime
from typing import Any

import aiosqlite

from app.agent.attachments import (
    MAX_IMAGE_RAW_BYTES,
    MAX_PDF_RAW_BYTES,
    MAX_STANDALONE_ATTACHMENTS,
    detect_attachment_kind,
    save_uploaded_attachment,
)
from app.agent.daily_rotation import get_active_daily_conversation
from app.agent.loop import run_agent_chat_sync
from app.channels.discord.config import (
    DiscordRuntimeConfig,
    get_discord_runtime_config,
    is_user_allowed,
)
from app.channels.discord.notify_dispatch import (
    _BOT_MESSAGE_CACHE,
    _NOTIFY_MESSAGE_CACHE,
    classify_reaction_ack_status,
    lookup_bot_message,
    lookup_notify_message,
    record_bot_message,
    record_notify_message,
    resolve_discord_channel,
    send_shared_attachments_to_channel,
    split_message_content,
)
from app.channels.discord.views import build_draft_embed, create_draft_confirm_view
from app.core.database import get_db_connection
from app.notifications.service import acknowledge_notification

logger = logging.getLogger("channels.discord.messages")

__all__ = [
    "_BOT_MESSAGE_CACHE",
    "_NOTIFY_MESSAGE_CACHE",
    "handle_discord_message",
    "handle_discord_raw_reaction_add",
    "lookup_bot_message",
    "lookup_notify_message",
    "record_bot_message",
    "record_notify_message",
    "split_message_content",
]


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
    return await resolve_discord_channel(client, notify_id)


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


async def _ingest_discord_attachments(
    db: aiosqlite.Connection,
    message: Any,
    conv_id: int,
) -> tuple[list[int], list[str]]:
    """Download supported Discord images/PDFs within size/count limits and save them."""
    raw_atts = list(getattr(message, "attachments", None) or [])
    if not raw_atts:
        return [], []
    saved_ids: list[int] = []
    warnings: list[str] = []
    for att in raw_atts:
        fname = str(getattr(att, "filename", "") or "attachment")
        ctype = getattr(att, "content_type", None)
        try:
            kind, _ = detect_attachment_kind(fname, ctype)
        except ValueError:
            continue
        if len(saved_ids) >= MAX_STANDALONE_ATTACHMENTS:
            warnings.append(f"單則訊息最多處理 {MAX_STANDALONE_ATTACHMENTS} 個附件，多檔或大份 PDF 建議改由網頁端分批上傳。")
            break
        size_limit = MAX_IMAGE_RAW_BYTES if kind == "image" else MAX_PDF_RAW_BYTES
        declared_size = int(getattr(att, "size", 0) or 0)
        if declared_size > size_limit:
            lim_mb = size_limit // (1024 * 1024)
            warnings.append(f"檔案 `{fname}` 超過 {lim_mb} MB 上限，大檔 PDF 請改由網頁端自動拆批上傳。")
            continue
        try:
            raw_bytes = await att.read()
            saved = await save_uploaded_attachment(
                db, filename=fname, raw_bytes=raw_bytes, content_type=ctype, conversation_id=conv_id,
            )
            saved_ids.append(saved.id)
        except (ValueError, OSError) as exc:
            warnings.append(f"附件 `{fname}` 處理失敗：{exc}")
    return saved_ids, warnings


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
    has_raw_attachments = bool(getattr(message, "attachments", None))
    if not clean_text and not has_raw_attachments:
        return

    async with message.channel.typing(), get_db_connection() as db:
        daily_conv = await get_active_daily_conversation(db, create_if_missing=True)
        assert daily_conv is not None
        conv_id = daily_conv.id
        attachment_ids, att_warnings = await _ingest_discord_attachments(db, message, conv_id)
        if not clean_text and not attachment_ids:
            if att_warnings:
                await message.reply("\n".join(att_warnings), mention_author=False)
            return
        chat_resp = await run_agent_chat_sync(
            db,
            user_message=clean_text,
            conversation_id=conv_id,
            channel="discord",
            attachment_ids=attachment_ids,
        )

    bubbles = chat_resp.bubbles if chat_resp.bubbles else [chat_resp.reply]
    if att_warnings:
        bubbles = [*att_warnings, *bubbles]
    drafts = chat_resp.transaction_drafts or []
    asst_id = chat_resp.assistant_message_id

    shared_attachments = list(chat_resp.attachments or [])

    if drafts:
        notify_target = await _resolve_dedicated_notify_channel(client, cfg, current_channel_id)
        if notify_target is not None:
            # Send natural text bubbles in #chat, move big DraftConfirmView cards to #notify
            await _send_bubbles_to_channel(
                message, bubbles, attach_drafts_inline=None, assistant_msg_id=asst_id
            )
            if shared_attachments:
                await send_shared_attachments_to_channel(message.channel, shared_attachments)
            for draft in drafts:
                embed = build_draft_embed(draft)
                view = create_draft_confirm_view(draft)
                await notify_target.send(embed=embed, view=view)
            return

    # Fallback: no dedicated #notify channel (or same channel) -> send inline
    await _send_bubbles_to_channel(
        message, bubbles, attach_drafts_inline=drafts, assistant_msg_id=asst_id
    )
    if shared_attachments:
        await send_shared_attachments_to_channel(message.channel, shared_attachments)


async def handle_discord_raw_reaction_add(client: Any, payload: Any) -> bool:
    """Record allowlisted Discord emoji reactions and auto-ack #notify notifications."""
    try:
        if not getattr(client, "user", None):
            return False
        user_id = getattr(payload, "user_id", None)
        if user_id is None or user_id == client.user.id:
            return False

        msg_id_str = str(getattr(payload, "message_id", "")).strip()
        if not msg_id_str:
            return False

        notify_cached = lookup_notify_message(msg_id_str)
        bot_cached = lookup_bot_message(msg_id_str)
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

            if notify_cached is not None:
                notif_id, rule_name = notify_cached
                ack_status = classify_reaction_ack_status(emoji_obj)
                if notif_id is not None and ack_status is not None:
                    await acknowledge_notification(db, notif_id, ack_status, channel="discord")
                local_msg_id = bot_cached[0] if bot_cached is not None else None
                snippet = rule_name or (bot_cached[1] if bot_cached is not None else "")
            else:
                local_msg_id, snippet = bot_cached if bot_cached is not None else (None, "")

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
