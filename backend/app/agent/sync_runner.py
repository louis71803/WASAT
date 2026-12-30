"""Synchronous SSE collector and small loop helpers extracted from agent/loop.py."""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator, Callable
from typing import Any

import aiosqlite

from app.agent.daily_rotation import get_active_daily_conversation
from app.agent.history import ensure_conversation
from app.agent.schemas import (
    AttachmentSummary,
    ChatResponse,
    ToolExecutionCard,
    ToolReceipt,
)
from app.agent.vision_bridge import (
    PreparedMultimodalTurn,
    fallback_to_two_stage,
    is_multimodal_tool_error,
)
from app.decision.avatar_director import decide_avatar_cue
from app.llm.base import LLMClient, LLMConfigurationError, LLMResponse
from app.llm.sampling import SamplingProfile, build_supported_sampling_kwargs

logger = logging.getLogger("agent.sync_runner")

_CONTEXT_OVERFLOW_MARKERS = (
    "context_length_exceeded",
    "context length",
    "maximum context",
    "token limit",
    "too many tokens",
    "tokens exceed",
    "prompt is too long",
    "input is too long",
    "request too large",
    "payload too large",
    "error code: 400",
    "status 400",
    "http 400",
    "bad request",
    "error code: 413",
)


def format_llm_error_message(exc: LLMConfigurationError) -> str:
    """Convert raw upstream LLM HTTP 400 / context overflow errors into friendly Chinese copy."""
    raw = (exc.message or str(exc)).strip()
    lowered = raw.lower()
    if any(marker in lowered for marker in _CONTEXT_OVERFLOW_MARKERS):
        return (
            "這輪內容或附件總量超過目前模型的單次上限，"
            "建議減少同時附加的檔案數量或開啟新對話再試一次。"
        )
    return f"LLM 設定錯誤或尚未配置：{raw}"


async def invoke_llm_step_with_recovery(
    db: aiosqlite.Connection,
    llm: LLMClient,
    *,
    step: int,
    messages: list[dict[str, Any]],
    active_tools: list[dict[str, Any]] | None,
    prepared: PreparedMultimodalTurn,
    user_message: str,
    bound_atts: list[AttachmentSummary],
    sampling: SamplingProfile | None = None,
) -> tuple[LLMResponse | None, PreparedMultimodalTurn, str | None]:
    """Run one LLM step with multimodal 400 fallback and safe timeout/network error formatting."""
    sampling_kw = build_supported_sampling_kwargs(llm.chat, sampling) if sampling is not None else {}
    try:
        resp = await llm.chat(messages=messages, tools=active_tools, **sampling_kw)
        return resp, prepared, None
    except LLMConfigurationError as exc:
        if step == 1 and prepared.direct_fast_path and bound_atts and is_multimodal_tool_error(exc):
            next_prep = await fallback_to_two_stage(db, user_message, bound_atts)
            messages[-1] = {"role": "user", "content": next_prep.augmented_user_text}
            try:
                resp = await llm.chat(messages=messages, tools=active_tools, **sampling_kw)
                return resp, next_prep, None
            except (LLMConfigurationError, OSError, RuntimeError, TimeoutError, ValueError) as retry_exc:
                err_obj = retry_exc if isinstance(retry_exc, LLMConfigurationError) else LLMConfigurationError(str(retry_exc))
                return None, next_prep, format_llm_error_message(err_obj)
        return None, prepared, format_llm_error_message(exc)
    except (OSError, RuntimeError, TimeoutError, ValueError) as exc:
        return None, prepared, format_llm_error_message(LLMConfigurationError(str(exc)))


def record_shared_attachment_id(
    shared_ids: list[int],
    tool_name: str,
    outcome_data: dict[str, Any],
    limit: int = 4,
) -> None:
    """Append deduplicated shared_attachment_id from send_attachment tool results (up to limit)."""
    if tool_name != "send_attachment" or outcome_data.get("ok") is not True:
        return
    raw_id = outcome_data.get("shared_attachment_id")
    if isinstance(raw_id, int) and raw_id not in shared_ids and len(shared_ids) < limit:
        shared_ids.append(raw_id)


async def resolve_avatar_cue_dict(
    db: aiosqlite.Connection,
    *,
    user_text: str,
    assistant_reply: str,
    tool_names_used: list[str],
    mood_energy: str,
    had_error: bool,
) -> dict[str, Any] | None:
    """Safely evaluate Gate 4 avatar cue without blocking the SSE done event."""
    try:
        cue = await decide_avatar_cue(
            db,
            user_text=user_text,
            assistant_reply=assistant_reply,
            tool_names_used=tool_names_used,
            user_mood_energy=mood_energy,
            had_error=had_error,
        )
        return cue.model_dump() if cue is not None else None
    except Exception as exc:  # noqa: BLE001 — Gate 4 never blocks done event
        logger.debug("Gate 4 avatar cue skipped due to error: %s", exc)
        return None


def format_sse_event(event_type: str, data: dict[str, Any]) -> str:
    """Format a Server-Sent Event frame."""
    return f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def is_bubble_split_enabled(db: aiosqlite.Connection) -> bool:
    """Return True unless chat_bubble_split_enabled is explicitly turned off."""
    cur = await db.execute("SELECT value FROM app_settings WHERE key = 'chat_bubble_split_enabled'")
    row = await cur.fetchone()
    if not row:
        return True
    return str(row["value"]).strip().lower() not in ("0", "false", "no", "off")


async def resolve_conversation_id(
    db: aiosqlite.Connection,
    conversation_id: int | None,
    user_message: str,
    channel: str,
) -> int:
    """Resolve active daily main thread or create/fetch the specified conversation ID."""
    if conversation_id is None and channel == "main":
        daily = await get_active_daily_conversation(db, create_if_missing=True)
        assert daily is not None
        return daily.id
    return await ensure_conversation(db, conversation_id, user_message, channel)


def build_decision_user_input(user_message: str, bound_atts: list[AttachmentSummary]) -> str:
    """Compose compact Gate 1 input combining user text with attachment category/excerpt."""
    base = user_message.strip()
    if not bound_atts:
        return base
    att_bits: list[str] = []
    for att in bound_atts[:4]:
        snip = (att.extracted_text or "").replace("\n", " ").strip()[:300]
        att_bits.append(f"[{att.file_category}: {att.filename}] {snip}".strip())
    att_block = "\n".join(att_bits)
    return f"{base}\n{att_block}".strip() if base else att_block


async def collect_agent_chat_stream(
    stream_fn: Callable[..., AsyncIterator[str]],
    db: aiosqlite.Connection,
    user_message: str,
    conversation_id: int | None = None,
    channel: str = "web",
    max_steps: int = 6,
    attachment_ids: list[int] | None = None,
) -> ChatResponse:
    """Collect SSE frames from stream_agent_chat into a single structured ChatResponse."""
    conv_id = conversation_id or 1
    reply_parts: list[str] = []
    tool_cards: list[ToolExecutionCard] = []
    tool_receipts: list[ToolReceipt] = []
    pending_tools: dict[str, ToolExecutionCard] = {}
    drafts: list[dict[str, Any]] = []
    shared_attachments: list[AttachmentSummary] = []
    bubbles: list[str] = []
    avatar_cue: dict[str, Any] | None = None
    sticker: dict[str, Any] | None = None
    assistant_message_id: int | None = None
    steps_used = 1

    async for raw_frame in stream_fn(
        db,
        user_message=user_message,
        conversation_id=conversation_id,
        channel=channel,
        max_steps=max_steps,
        attachment_ids=attachment_ids,
    ):
        lines = [ln for ln in raw_frame.strip().split("\n") if ln]
        if len(lines) < 2:
            continue
        ev_type = lines[0].replace("event: ", "").strip()
        payload = json.loads(lines[1].replace("data: ", ""))
        if ev_type == "meta":
            conv_id = int(payload["conversation_id"])
        elif ev_type == "text_delta":
            reply_parts.append(str(payload.get("delta", "")))
        elif ev_type == "tool_call":
            card = ToolExecutionCard(
                tool_name=str(payload["tool_name"]),
                arguments=payload.get("arguments", {}),
            )
            pending_tools[str(payload["id"])] = card
            tool_cards.append(card)
        elif ev_type == "tool_result":
            card_ref = pending_tools.get(str(payload["id"]))
            if card_ref is not None:
                card_ref.result = payload.get("result")
        elif ev_type == "transaction_draft":
            drafts.append(payload)
        elif ev_type == "assistant_attachments":
            raw_atts = payload.get("attachments")
            if isinstance(raw_atts, list):
                shared_attachments = [AttachmentSummary(**a) for a in raw_atts if isinstance(a, dict)]
        elif ev_type == "tool_receipts":
            raw_receipts = payload.get("receipts")
            if isinstance(raw_receipts, list):
                tool_receipts = [ToolReceipt(**r) for r in raw_receipts if isinstance(r, dict)]
        elif ev_type == "avatar_cue":
            avatar_cue = payload
        elif ev_type == "assistant_sticker":
            if isinstance(payload.get("sticker"), dict):
                sticker = payload["sticker"]
        elif ev_type == "done":
            steps_used = int(payload.get("steps_used", 1))
            if payload.get("message_id") is not None:
                assistant_message_id = int(payload["message_id"])
            raw_b = payload.get("bubbles")
            if isinstance(raw_b, list):
                bubbles = [str(b) for b in raw_b if str(b).strip()]
            if not shared_attachments and isinstance(payload.get("attachments"), list):
                shared_attachments = [AttachmentSummary(**a) for a in payload["attachments"] if isinstance(a, dict)]
            if not tool_receipts and isinstance(payload.get("tool_receipts"), list):
                tool_receipts = [ToolReceipt(**r) for r in payload["tool_receipts"] if isinstance(r, dict)]
            if avatar_cue is None and isinstance(payload.get("avatar_cue"), dict):
                avatar_cue = payload["avatar_cue"]
            if sticker is None and isinstance(payload.get("sticker"), dict):
                sticker = payload["sticker"]

    reply_text = "".join(reply_parts)
    if not bubbles and reply_text:
        bubbles = [reply_text]
    conv_row = await (await db.execute("SELECT persona_id FROM conversations WHERE id = ?", (conv_id,))).fetchone()
    conv_persona_id = int(conv_row["persona_id"]) if conv_row and conv_row["persona_id"] is not None else None
    return ChatResponse(
        conversation_id=conv_id,
        reply=reply_text,
        bubbles=bubbles,
        assistant_message_id=assistant_message_id,
        steps_used=steps_used,
        tool_cards=tool_cards,
        tool_receipts=tool_receipts,
        transaction_drafts=drafts,
        attachments=shared_attachments,
        avatar_cue=avatar_cue,
        sticker=sticker,
        persona_id=conv_persona_id,
    )


async def run_agent_chat_sync(
    db: aiosqlite.Connection,
    user_message: str,
    conversation_id: int | None = None,
    channel: str = "web",
    max_steps: int = 6,
    attachment_ids: list[int] | None = None,
) -> ChatResponse:
    """Collect the SSE stream into a single structured ChatResponse (for stream=False)."""
    from app.agent.loop import stream_agent_chat

    return await collect_agent_chat_stream(
        stream_agent_chat,
        db,
        user_message=user_message,
        conversation_id=conversation_id,
        channel=channel,
        max_steps=max_steps,
        attachment_ids=attachment_ids,
    )
