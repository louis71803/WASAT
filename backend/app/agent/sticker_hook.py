"""Sticker tool (`send_sticker`), turn EMA hooks, reply attachment, and history memory."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

import aiosqlite

from app.agent.schemas import AttachmentSummary
from app.stickers.config import is_sticker_enabled
from app.stickers.ema import update_ema_for_user_turn
from app.stickers.schemas import StickerPayload
from app.stickers.selector import (
    attach_sticker_to_message,
    find_sticker_for_query,
    get_stickers_by_message_ids,
    select_reply_sticker,
)

logger = logging.getLogger("agent.sticker_hook")

_STICKER_NOUN_RE = re.compile(r"giphy|klipy|\bgif\b|動圖|梗圖|貼圖|表情包", re.IGNORECASE)
_STICKER_ACTION_RE = re.compile(
    r"發|傳|丟|給|來|找|搜|看|甩|有嗎|有沒有|可不可以|能不能|不能|想看|來一張",
    re.IGNORECASE,
)
_EXPLICIT_STICKER_REQ_RE = re.compile(
    r"鬥圖|(send|show|find|search|post)\s+(me\s+)?(a\s+|an\s+)?(meme|sticker|gif|giphy|klipy)",
    re.IGNORECASE,
)

SEND_STICKER_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "send_sticker",
        "description": (
            "Search and attach a meme, sticker, or online GIF (GIPHY/Klipy) to this reply. "
            "When searching online GIPHY/Klipy GIFs, provide concise 1-3 English keywords in `query` "
            "(e.g. 'megumin explosion', 'anime smug', 'laughing cat'); for local Chinese memes, "
            "Chinese keywords may also be included. Set `prefer_online=true` whenever the user "
            "mentions GIPHY, Klipy, GIF, or 動圖."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search keywords (1-3 concise English words for GIPHY/Klipy, or Chinese tags for local library).",
                },
                "mood": {
                    "type": "string",
                    "description": "Optional mood label: laugh, smug, tsundere, surprised, caring, shy, unimpressed, yummy, angry, sad, playful, panic.",
                },
                "prefer_online": {
                    "type": "boolean",
                    "description": "Set true to prioritize online GIPHY/Klipy GIF search when user asks for GIF/Giphy/動圖.",
                },
            },
            "required": ["query"],
        },
    },
}


def is_explicit_sticker_request(user_text: str) -> bool:
    """Return True when the user explicitly asks the companion to send a meme/sticker/GIF."""
    text = user_text or ""
    if _EXPLICIT_STICKER_REQ_RE.search(text):
        return True
    return bool(_STICKER_NOUN_RE.search(text) and _STICKER_ACTION_RE.search(text))


async def execute_send_sticker(
    db: aiosqlite.Connection,
    args: dict[str, Any],
) -> dict[str, Any]:
    """Execute the `send_sticker` Agent tool against local catalog and/or online GIPHY/Klipy."""
    if not await is_sticker_enabled(db):
        return {
            "ok": False,
            "reason": "sticker_disabled",
            "message": "貼圖與梗圖互動功能目前已關閉，請先到設定頁開啟後再試。",
        }
    query = str(args.get("query") or "").strip()
    mood = str(args.get("mood") or "").strip() or None
    prefer_online = bool(args.get("prefer_online", False))
    chosen, err = await find_sticker_for_query(
        db,
        query=query,
        mood=mood,
        prefer_online=prefer_online,
    )
    if chosen is not None:
        return {
            "ok": True,
            "selected_sticker": chosen.model_dump(),
            "message": "已選好貼圖/動圖並將隨本輪回覆自動發出，請直接用自然口語接話，不要貼出圖片網址也不要說無法發圖。",
        }
    reason = err or "no_matching_sticker"
    return {
        "ok": False,
        "reason": reason,
        "message": f"目前無法取得適合的貼圖或動圖（{reason}）。",
    }


def extract_tool_selected_sticker(
    tool_name: str,
    result_payload: dict[str, Any] | str,
) -> dict[str, Any] | None:
    """Extract the selected sticker dict from a successful `send_sticker` tool result."""
    if tool_name != "send_sticker":
        return None
    data: Any = result_payload
    if isinstance(result_payload, str):
        try:
            data = json.loads(result_payload)
        except (json.JSONDecodeError, TypeError):
            return None
    if not isinstance(data, dict) or data.get("ok") is not True:
        return None
    selected = data.get("selected_sticker")
    return selected if isinstance(selected, dict) and selected.get("url") else None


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
    tool_selected_sticker: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Persist tool-selected sticker (skipping duplicate draw) or run background EMA selector."""
    try:
        if tool_selected_sticker is not None:
            chosen = StickerPayload.model_validate(tool_selected_sticker)
        else:
            expr = str(avatar_cue_dict.get("expression") or "") if isinstance(avatar_cue_dict, dict) else None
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


async def load_sticker_history_notes(
    db: aiosqlite.Connection,
    chronological_rows: list[dict[str, Any]],
) -> dict[int, str]:
    """Batch-load read-only sticker annotations for historical assistant messages (1 SQL query)."""
    asst_ids = [
        int(row["id"])
        for row in chronological_rows
        if str(row.get("role")) == "assistant"
        and not row.get("tool_calls_json")
        and row.get("id") is not None
    ]
    if not asst_ids:
        return {}
    stickers = await get_stickers_by_message_ids(db, asst_ids)
    notes: dict[int, str] = {}
    for mid, payload in stickers.items():
        label = (payload.title or "").strip() or payload.source
        notes[mid] = f"\n[你先前隨附發出的貼圖/動圖：{label}]"
    return notes
