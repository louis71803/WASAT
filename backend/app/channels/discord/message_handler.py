"""Discord incoming message handler: #notify silence, per-persona daily thread, bubbles, and drafts."""

import asyncio
import logging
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
from app.agent.react_only import evaluate_discord_react_only
from app.agent.reply_context import prepend_reply_prefix
from app.channels.discord.config import (
    DiscordRuntimeConfig,
    get_discord_runtime_config,
    is_user_allowed,
)
from app.channels.discord.notify_dispatch import (
    resolve_discord_channel,
    send_shared_attachments_to_channel,
    split_message_content,
)
from app.channels.discord.reactions import (
    _BOT_MESSAGE_CACHE,
    _NOTIFY_MESSAGE_CACHE,
    handle_discord_raw_reaction_add,
    lookup_bot_message,
    lookup_notify_message,
    record_bot_message,
    record_notify_message,
)
from app.channels.discord.reply_context import extract_discord_reply_prefix
from app.channels.discord.sticker_delivery import send_reply_sticker_to_channel
from app.channels.discord.sticker_intake import collect_discord_stickers_and_gifs
from app.channels.discord.views import build_draft_embed, create_draft_confirm_view
from app.core.database import get_db_connection
from app.core.events import UserRepliedEvent, event_bus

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
    "should_accept_discord_message",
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
    persona_id: int | None = None,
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
                record_bot_message(sent_id, assistant_msg_id, chunk, persona_id=persona_id)


async def _ingest_discord_attachments(
    db: aiosqlite.Connection,
    message: Any,
    conv_id: int,
    *,
    raw_attachments: list[Any] | None = None,
) -> tuple[list[int], list[str]]:
    """Download supported Discord images/PDFs within size/count limits and save them."""
    raw_atts = list(raw_attachments if raw_attachments is not None else (getattr(message, "attachments", None) or []))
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


def should_accept_discord_message(
    client: Any,
    message: Any,
    cfg: DiscordRuntimeConfig,
) -> tuple[bool, str]:
    """Validate bot self-ignore, allowlist, #notify silence, and channel routing; return (ok, clean_text)."""
    if not client.user or message.author.id == client.user.id:
        return False, ""
    if not is_user_allowed(message.author.id, cfg.allowed_user_id):
        return False, ""
    current_channel_id = str(getattr(message.channel, "id", ""))
    if _is_dedicated_notify_channel(current_channel_id, cfg):
        return False, ""
    is_dm = bool(getattr(message.channel, "type", None) and str(message.channel.type) == "private")
    is_designated = bool(cfg.chat_channel_id and current_channel_id == cfg.chat_channel_id)
    is_mentioned = client.user in getattr(message, "mentions", [])
    if not (is_dm or is_designated or is_mentioned):
        return False, ""
    clean_text = str(message.content or "").replace(f"<@{client.user.id}>", "").strip()
    return True, clean_text


async def _try_add_discord_reaction(message: Any, emoji: str) -> bool:
    add_fn = getattr(message, "add_reaction", None)
    if not callable(add_fn):
        return False
    try:
        await add_fn(emoji)
        return True
    except Exception as exc:  # noqa: BLE001 — fall back to normal text reply on permission/API error
        logger.debug("Discord add_reaction(%s) failed, falling back to text reply: %s", emoji, exc)
        return False


async def handle_discord_message(
    client: Any,
    message: Any,
    *,
    merged_content: str | None = None,
    merged_attachments: list[Any] | None = None,
    merged_stickers: list[Any] | None = None,
    reference_message: Any | None = None,
) -> None:
    """Route incoming Discord message with #notify silence, stickers/GIFs, react_only, bubbles, and drafts."""
    if not client.user or message.author.id == client.user.id:
        return

    async with get_db_connection() as db:
        cfg = await get_discord_runtime_config(db)

    accepted, default_clean = should_accept_discord_message(client, message, cfg)
    if not accepted:
        return

    current_channel_id = str(getattr(message.channel, "id", ""))
    clean_text = merged_content.strip() if merged_content is not None else default_clean
    effective_raw_atts = (
        list(merged_attachments) if merged_attachments is not None else list(getattr(message, "attachments", None) or [])
    )
    effective_stickers = (
        list(merged_stickers) if merged_stickers is not None else list(getattr(message, "stickers", None) or [])
    )
    if not clean_text and not effective_raw_atts and not effective_stickers:
        return

    async with get_db_connection() as db:
        daily_conv = await get_active_daily_conversation(db, create_if_missing=True)
        assert daily_conv is not None
        conv_id = daily_conv.id
        attachment_ids, att_warnings = await _ingest_discord_attachments(
            db, message, conv_id, raw_attachments=effective_raw_atts
        )
        sticker_att_ids, clean_text, had_visual_media = await collect_discord_stickers_and_gifs(
            db,
            message=message,
            raw_text=clean_text,
            stickers=effective_stickers,
            conv_id=conv_id,
            remaining_slots=max(0, MAX_STANDALONE_ATTACHMENTS - len(attachment_ids)),
        )
        attachment_ids.extend(sticker_att_ids)
        if not clean_text and not attachment_ids:
            if att_warnings:
                await message.reply("\n".join(att_warnings), mention_author=False)
            return
        reply_prefix = await extract_discord_reply_prefix(
            db, reference_message or message, getattr(client.user, "id", None)
        )
        react_verdict = await evaluate_discord_react_only(
            db,
            conversation_id=conv_id,
            user_text=clean_text,
            has_attachments=bool(attachment_ids or effective_raw_atts or had_visual_media),
            has_reply_prefix=bool(reply_prefix),
        )
        if react_verdict.react_only and react_verdict.emoji and await _try_add_discord_reaction(message, react_verdict.emoji):
            await db.execute(
                "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', ?)",
                (conv_id, clean_text),
            )
            await db.execute("UPDATE conversations SET updated_at = datetime('now') WHERE id = ?", (conv_id,))
            await db.commit()
            await event_bus.publish(UserRepliedEvent(channel="discord", conversation_id=conv_id))
            return
        effective_text = prepend_reply_prefix(clean_text, reply_prefix)
        async with message.channel.typing():
            chat_resp = await run_agent_chat_sync(
                db, user_message=effective_text, conversation_id=conv_id, channel="discord", attachment_ids=attachment_ids,
            )

    bubbles = [*att_warnings, *(chat_resp.bubbles if chat_resp.bubbles else [chat_resp.reply])]
    drafts = chat_resp.transaction_drafts or []
    asst_id = chat_resp.assistant_message_id
    pid = chat_resp.persona_id or daily_conv.persona_id
    shared_attachments = list(chat_resp.attachments or [])
    reply_sticker = getattr(chat_resp, "sticker", None)
    notify_target = await _resolve_dedicated_notify_channel(client, cfg, current_channel_id) if drafts else None

    await _send_bubbles_to_channel(
        message, bubbles, attach_drafts_inline=None if notify_target else drafts, assistant_msg_id=asst_id, persona_id=pid
    )
    if shared_attachments:
        await send_shared_attachments_to_channel(message.channel, shared_attachments)
    if reply_sticker:
        await send_reply_sticker_to_channel(message.channel, reply_sticker, assistant_msg_id=asst_id, persona_id=pid)
    if notify_target is not None:
        for draft in drafts:
            await notify_target.send(embed=build_draft_embed(draft), view=create_draft_confirm_view(draft))
