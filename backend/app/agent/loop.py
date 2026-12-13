"""Controlled Agent conversation loop (max_steps=6) with SSE streaming and HITL draft cards."""

import json
from collections.abc import AsyncIterator
from typing import Any

import aiosqlite

from app.agent.conversations import get_conversation_detail, list_conversations
from app.agent.memory import format_l1_profile_markdown
from app.agent.persona import build_system_prompt
from app.agent.schemas import (
    ChatResponse,
    ToolExecutionCard,
)
from app.agent.tools import AGENT_TOOLS_SCHEMA, dispatch_agent_tool
from app.llm.base import LLMConfigurationError
from app.llm.factory import create_llm_client

MAX_AGENT_STEPS = 6
HISTORY_MESSAGE_WINDOW = 40


def _sse_event(event_type: str, data: dict[str, Any]) -> str:
    """Format a Server-Sent Event frame."""
    return f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _ensure_conversation(
    db: aiosqlite.Connection,
    conversation_id: int | None,
    first_message: str,
    channel: str = "web",
) -> int:
    if conversation_id is not None:
        cursor = await db.execute(
            "SELECT id FROM conversations WHERE id = ?",
            (conversation_id,),
        )
        if await cursor.fetchone():
            return conversation_id

    title = first_message.strip()[:40] or "New Conversation"
    ins = await db.execute(
        """
        INSERT INTO conversations (title, channel, created_at, updated_at)
        VALUES (?, ?, datetime('now'), datetime('now'))
        """,
        (title, channel),
    )
    await db.commit()
    return ins.lastrowid or 1


async def _load_history_messages(
    db: aiosqlite.Connection,
    conversation_id: int,
    limit: int = HISTORY_MESSAGE_WINDOW,
) -> list[dict[str, Any]]:
    """Load the latest N messages in chronological order, restoring tool calls and pruning orphan tool outputs."""
    cursor = await db.execute(
        """
        SELECT role, content, tool_calls_json FROM messages
        WHERE conversation_id = ?
        ORDER BY id DESC
        LIMIT ?
        """,
        (conversation_id, limit),
    )
    rows = await cursor.fetchall()
    if not rows:
        return []

    # Reverse back to chronological order (oldest to newest)
    raw_history: list[dict[str, Any]] = []
    for r in reversed(rows):
        role = str(r["role"])
        content = str(r["content"] or "")
        tc_json = r["tool_calls_json"]

        if role == "assistant" and tc_json:
            try:
                tc_payload = json.loads(tc_json)
                raw_history.append({"role": "assistant", "content": content, "tool_calls": tc_payload})
            except (json.JSONDecodeError, TypeError):
                raw_history.append({"role": "assistant", "content": content})
        elif role == "tool":
            tool_call_id, tool_name = "call_fallback", "tool"
            if tc_json:
                try:
                    meta = json.loads(tc_json)
                    if isinstance(meta, dict):
                        tool_call_id = meta.get("tool_call_id", tool_call_id)
                        tool_name = meta.get("name", tool_name)
                except (json.JSONDecodeError, TypeError):
                    pass
            raw_history.append({
                "role": "tool",
                "tool_call_id": tool_call_id,
                "name": tool_name,
                "content": content,
            })
        elif role in ("user", "assistant"):
            raw_history.append({"role": role, "content": content})

    # Guard: Prune any orphan 'tool' messages at the start of sliding window
    # whose parent 'assistant(tool_calls)' was cut off by the LIMIT boundary
    while raw_history and raw_history[0].get("role") == "tool":
        raw_history.pop(0)

    return raw_history


async def stream_agent_chat(
    db: aiosqlite.Connection,
    user_message: str,
    conversation_id: int | None = None,
    channel: str = "web",
    max_steps: int = MAX_AGENT_STEPS,
) -> AsyncIterator[str]:
    """Run the Agent loop up to max_steps=6 and yield SSE frames for text, tools, and HITL drafts."""
    conv_id = await _ensure_conversation(db, conversation_id, user_message, channel)
    yield _sse_event("meta", {"conversation_id": conv_id})

    msg_cnt_cur = await db.execute("SELECT COUNT(*) AS cnt FROM messages")
    msg_cnt_row = await msg_cnt_cur.fetchone()
    is_first_chat = bool(msg_cnt_row and int(msg_cnt_row["cnt"]) == 0)

    l1_block = await format_l1_profile_markdown(db)
    sys_prompt = await build_system_prompt(
        db,
        l1_profile_block=l1_block,
        is_first_conversation=is_first_chat,
    )

    # 1. Load latest history window before persisting current user message
    history = await _load_history_messages(db, conv_id, limit=HISTORY_MESSAGE_WINDOW)

    # 2. Persist current user message
    await db.execute(
        "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', ?)",
        (conv_id, user_message),
    )
    await db.commit()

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

    await db.execute(
        "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'assistant', ?)",
        (conv_id, final_reply),
    )
    await db.execute(
        "UPDATE conversations SET updated_at = datetime('now') WHERE id = ?",
        (conv_id,),
    )
    await db.commit()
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
    "get_conversation_detail",
    "list_conversations",
    "run_agent_chat_sync",
    "stream_agent_chat",
]
