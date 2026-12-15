"""Controlled Agent conversation loop (max_steps=6) with SSE streaming and HITL draft cards."""

import json
from collections.abc import AsyncIterator
from typing import Any

import aiosqlite

from app.agent.conversations import get_conversation_detail, list_conversations
from app.agent.history import (
    HISTORY_MESSAGE_WINDOW,
    ensure_conversation,
    load_history_messages,
    persist_tool_call_message,
    persist_tool_result_message,
)
from app.agent.hybrid_search import build_auto_recall_block
from app.agent.memory import format_l1_profile_markdown
from app.agent.persona import build_system_prompt
from app.agent.schemas import ChatResponse, ToolExecutionCard
from app.agent.tools import AGENT_TOOLS_SCHEMA, dispatch_agent_tool
from app.agent.vector_memory import MIN_MESSAGE_INDEX_LEN
from app.core.events import MemoryIndexRequestedEvent, UserRepliedEvent, event_bus
from app.llm.base import LLMConfigurationError
from app.llm.factory import create_llm_client

MAX_AGENT_STEPS = 6

# Compatibility aliases for tests and external callers
_ensure_conversation = ensure_conversation
_load_history_messages = load_history_messages


def _sse_event(event_type: str, data: dict[str, Any]) -> str:
    """Format a Server-Sent Event frame."""
    return f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def stream_agent_chat(
    db: aiosqlite.Connection,
    user_message: str,
    conversation_id: int | None = None,
    channel: str = "web",
    max_steps: int = MAX_AGENT_STEPS,
) -> AsyncIterator[str]:
    """Run the Agent loop up to max_steps=6 and yield SSE frames for text, tools, and HITL drafts."""
    conv_id = await ensure_conversation(db, conversation_id, user_message, channel)
    yield _sse_event("meta", {"conversation_id": conv_id})

    # Notify EventBus that user replied, immediately clearing transient notifications on terminals
    await event_bus.publish(UserRepliedEvent(channel=channel, conversation_id=conv_id))

    msg_cnt_cur = await db.execute("SELECT COUNT(*) AS cnt FROM messages")
    msg_cnt_row = await msg_cnt_cur.fetchone()
    is_first_chat = bool(msg_cnt_row and int(msg_cnt_row["cnt"]) == 0)

    # 1. Load latest history window and recent IDs before persisting current user message
    recent_id_rows = await (
        await db.execute(
            "SELECT id FROM messages WHERE conversation_id = ? ORDER BY id DESC LIMIT ?",
            (conv_id, HISTORY_MESSAGE_WINDOW),
        )
    ).fetchall()
    recent_message_ids = {int(r["id"]) for r in recent_id_rows}

    l1_block = await format_l1_profile_markdown(db)
    recalled_block = await build_auto_recall_block(db, user_message, conv_id, recent_message_ids)
    sys_prompt = await build_system_prompt(
        db,
        l1_profile_block=l1_block,
        is_first_conversation=is_first_chat,
        recalled_memory_block=recalled_block,
    )

    history = await load_history_messages(db, conv_id, limit=HISTORY_MESSAGE_WINDOW)

    # 2. Persist current user message
    user_ins = await db.execute(
        "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', ?)",
        (conv_id, user_message),
    )
    user_msg_id = user_ins.lastrowid
    await db.commit()
    if user_msg_id and len(user_message.strip()) >= MIN_MESSAGE_INDEX_LEN:
        await event_bus.publish(
            MemoryIndexRequestedEvent(
                source_type="message",
                source_id=int(user_msg_id),
                conversation_id=conv_id,
            )
        )

    # 3. Assemble messages for LLM: exactly 1 copy of current user_message at the end
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": sys_prompt},
        *history,
        {"role": "user", "content": user_message},
    ]

    llm = await create_llm_client(db)
    step = 0
    final_reply = ""

    while step < max_steps:
        step += 1
        try:
            resp = await llm.chat(messages=messages, tools=AGENT_TOOLS_SCHEMA)
        except LLMConfigurationError as exc:
            err_msg = f"LLM 設定錯誤或尚未配置：{exc.message}"
            yield _sse_event("text_delta", {"delta": err_msg})
            final_reply = err_msg
            break

        if not resp.tool_calls:
            final_reply = resp.content.strip()
            if final_reply:
                yield _sse_event("text_delta", {"delta": final_reply})
            break

        assistant_tc_payload = [
            {
                "id": tc.id,
                "type": "function",
                "function": {"name": tc.name, "arguments": tc.arguments_json},
            }
            for tc in resp.tool_calls
        ]
        messages.append(
            {
                "role": "assistant",
                "content": resp.content or "",
                "tool_calls": assistant_tc_payload,
            }
        )
        # Persist assistant tool-call turn into SQLite
        await persist_tool_call_message(
            db, conv_id, resp.content or "", assistant_tc_payload
        )

        for tc in resp.tool_calls:
            try:
                parsed_args = json.loads(tc.arguments_json) if tc.arguments_json else {}
            except json.JSONDecodeError:
                parsed_args = {}

            yield _sse_event(
                "tool_call",
                {"id": tc.id, "tool_name": tc.name, "arguments": parsed_args},
            )
            outcome = await dispatch_agent_tool(
                db,
                tool_name=tc.name,
                args=parsed_args,
                conversation_id=conv_id,
            )
            yield _sse_event(
                "tool_result",
                {"id": tc.id, "tool_name": tc.name, "result": outcome.data},
            )
            if outcome.draft_card is not None:
                yield _sse_event("transaction_draft", outcome.draft_card)

            # Persist tool execution turn into SQLite
            await persist_tool_result_message(
                db, conv_id, tc.id, tc.name, outcome.data
            )
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "name": tc.name,
                    "content": json.dumps(outcome.data, ensure_ascii=False),
                }
            )
    else:
        if not final_reply:
            final_reply = "已達單輪工具呼叫步數上限（max_steps=6），請確認目前結果或繼續指示。"
            yield _sse_event("text_delta", {"delta": final_reply})

    asst_ins = await db.execute(
        "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'assistant', ?)",
        (conv_id, final_reply),
    )
    asst_msg_id = asst_ins.lastrowid
    await db.execute(
        "UPDATE conversations SET updated_at = datetime('now') WHERE id = ?",
        (conv_id,),
    )
    await db.commit()
    if asst_msg_id and len(final_reply.strip()) >= MIN_MESSAGE_INDEX_LEN:
        await event_bus.publish(
            MemoryIndexRequestedEvent(
                source_type="message",
                source_id=int(asst_msg_id),
                conversation_id=conv_id,
            )
        )
    yield _sse_event("done", {"conversation_id": conv_id, "steps_used": step})


async def run_agent_chat_sync(
    db: aiosqlite.Connection,
    user_message: str,
    conversation_id: int | None = None,
    channel: str = "web",
    max_steps: int = MAX_AGENT_STEPS,
) -> ChatResponse:
    """Collect the SSE stream into a single structured ChatResponse (for stream=False)."""
    conv_id = conversation_id or 1
    reply_parts: list[str] = []
    tool_cards: list[ToolExecutionCard] = []
    pending_tools: dict[str, ToolExecutionCard] = {}
    drafts: list[dict[str, Any]] = []
    steps_used = 1

    async for raw_frame in stream_agent_chat(
        db,
        user_message=user_message,
        conversation_id=conversation_id,
        channel=channel,
        max_steps=max_steps,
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
        elif ev_type == "done":
            steps_used = int(payload.get("steps_used", 1))

    return ChatResponse(
        conversation_id=conv_id,
        reply="".join(reply_parts),
        steps_used=steps_used,
        tool_cards=tool_cards,
        transaction_drafts=drafts,
    )


__all__ = [
    "HISTORY_MESSAGE_WINDOW",
    "_ensure_conversation",
    "_load_history_messages",
    "get_conversation_detail",
    "list_conversations",
    "run_agent_chat_sync",
    "stream_agent_chat",
]
