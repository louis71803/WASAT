"""Minimal sticker turn hooks for agent/loop.py (EMA update + reply sticker selection)."""

from __future__ import annotations

import logging
import re
from typing import Any

import aiosqlite

from app.agent.schemas import AttachmentSummary
from app.stickers.ema import update_ema_for_user_turn
from app.stickers.selector import attach_sticker_to_message, select_reply_sticker

logger = logging.getLogger("agent.sticker_hook")

_EXPLICIT_STICKER_REQ_RE = re.compile(
    r"(發|傳|給我|來|甩)(一張|一個|張|個)?(梗圖|貼圖|表情包|動圖|gif|圖給我)"
    r"|鬥圖"
    r"|(send|show)\s+(me\s+)?(a\s+)?(meme|sticker|gif)",
    re.IGNORECASE,
)


def is_explicit_sticker_request(user_text: str) -> bool:
    """Return True when the user explicitly asks the companion to send a meme/sticker/GIF."""
    return bool(_EXPLICIT_STICKER_REQ_RE.search(user_text or ""))


async def record_turn_sticker_signal(
    db: aiosqlite.Connection,
    user_text: str,
    bound_attachments: list[AttachmentSummary],
) -> tuple[bool, bool]:
    """Update EMA based on user turn and return (user_sent_meme, explicit_request)."""
    user_sent_meme = any(a.file_category == "meme_sticker" for a in bound_attachments)
    explicit_req = is_explicit_sticker_request(user_text)
    try:
        await update_ema_for_user_turn(
            db,
            user_sent_meme=user_sent_meme,
            explicit_request=explicit_req,
        )
    except Exception as exc:  # noqa: BLE001 — sticker EMA update never blocks chat
        logger.debug("Skipped sticker EMA turn update: %s", exc)
    return user_sent_meme, explicit_req


async def resolve_and_persist_reply_sticker(
    db: aiosqlite.Connection,
    *,
    assistant_msg_id: int | None,
    user_text: str,
    assistant_reply: str,
    avatar_cue_dict: dict[str, Any] | None,
    user_mood_energy: str,
    used_tool_names: list[str],
    explicit_request: bool,
    user_sent_meme: bool = False,
) -> dict[str, Any] | None:
    """Select an optional reply sticker, persist message_sticker_refs, and return payload dict."""
    expr = str(avatar_cue_dict.get("expression") or "") if isinstance(avatar_cue_dict, dict) else None
    try:
        chosen = await select_reply_sticker(
            db,
            user_text=user_text,
            assistant_reply=assistant_reply,
            avatar_expression=expr,
            user_mood_energy=user_mood_energy,
            used_tool_names=used_tool_names,
            explicit_request=explicit_request,
            user_sent_meme=user_sent_meme,
        )
        if chosen is None:
            return None
        if assistant_msg_id is not None:
            await attach_sticker_to_message(db, assistant_msg_id, chosen)
        return chosen.model_dump()
    except Exception as exc:  # noqa: BLE001 — reply sticker never blocks chat done event
        logger.debug("Skipped reply sticker selection: %s", exc)
        return None
