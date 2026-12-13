"""Tests for Milestone 11.1: Agent Short-Term Memory Sliding Window and History Restoration."""

import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
from app.agent.loop import HISTORY_MESSAGE_WINDOW, stream_agent_chat
from app.core.database import get_db_connection, init_db
from app.llm.base import LLMChunk, LLMResponse
from app.llm.factory import set_llm_client_override


class SpyMemoryLLM:
    """Mock LLM that captures the exact messages list sent into chat()."""

    def __init__(self, reply: str = "知道了！") -> None:
        self.reply = reply
        self.captured_messages: list[dict[str, Any]] = []

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        # Snapshot messages
        self.captured_messages = [dict(m) for m in messages]
        return LLMResponse(content=self.reply, tool_calls=[], model="mock-spy-llm")

    async def stream_chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[LLMChunk]:
        self.captured_messages = [dict(m) for m in messages]
        yield LLMChunk(delta_text=self.reply, tool_calls=[], finish_reason="stop")

    async def test_connection(self) -> tuple[bool, str]:
        return True, "OK"


@pytest.mark.asyncio
async def test_agent_sliding_window_loads_latest_and_prevents_freeze(
    isolated_test_env: Path,
) -> None:
    """Verify that with > 35 messages, the sliding window loads the latest context, never freezes on ancient messages, and contains the user message exactly once."""
    await init_db(isolated_test_env)

    async with get_db_connection(isolated_test_env) as db:
        # Create conversation
        cur = await db.execute(
            "INSERT INTO conversations (title, channel, is_archived) VALUES ('長對話測試', 'web', 0)"
        )
        conv_id = cur.lastrowid or 1

        # Seed 42 historical messages
        # Messages 1 to 20: Old topics ("Google 日曆", "午餐 711")
        for i in range(1, 21):
            await db.execute(
                "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', ?)",
                (conv_id, f"舊話題問題 #{i}: 關於 Google 日曆與午餐 711"),
            )
            await db.execute(
                "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'assistant', ?)",
                (conv_id, f"舊話題回覆 #{i}: 好的，已處理 711 和日曆"),
            )

        # Messages 21 to 41: Mid & Recent topics ("洗衣服 40 現金", "4.30 打掃宿舍")
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', '幫我記一筆洗衣服 40 現金')",
            (conv_id,),
        )
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'assistant', '好的，已為您建立洗衣服 40 元記帳草稿')",
            (conv_id,),
        )
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', '明天 4.30 要打掃宿舍')",
            (conv_id,),
        )
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'assistant', '好的，已建立排程：明天 4:30 打掃宿舍')",
            (conv_id,),
        )
        await db.commit()

        # Spy LLM
        spy = SpyMemoryLLM(reply="沒問題，已經將時間調整為今天下午 4:30！")
        set_llm_client_override(spy)

        # Send latest message
        user_input = "我指的是今天 4:30 啦"
        async for _ in stream_agent_chat(db, user_input, conversation_id=conv_id):
            pass

        captured = spy.captured_messages
        assert len(captured) > 0

        # 1. Assert system prompt is first
        assert captured[0]["role"] == "system"

        # 2. Assert latest user input appears EXACTLY ONCE, right at the very end
        user_msgs = [m for m in captured if m["role"] == "user" and m["content"] == user_input]
        assert len(user_msgs) == 1
        assert captured[-1]["role"] == "user"
        assert captured[-1]["content"] == user_input

        # 3. Assert recent context is included
        all_contents = " ".join(str(m.get("content", "")) for m in captured)
        assert "洗衣服" in all_contents
        assert "打掃宿舍" in all_contents

        # 4. Assert earliest messages (e.g. #1, #2) were successfully truncated/slid out
        assert "舊話題問題 #1:" not in all_contents


@pytest.mark.asyncio
async def test_agent_sliding_window_prunes_orphan_tool_message(
    isolated_test_env: Path,
) -> None:
    """Verify that when sliding window boundary cuts between assistant(tool_calls) and tool, orphan tool message at the start is pruned to avoid API 400."""
    await init_db(isolated_test_env)

    async with get_db_connection(isolated_test_env) as db:
        cur = await db.execute(
            "INSERT INTO conversations (title, channel, is_archived) VALUES ('工具邊界截斷測試', 'web', 0)"
        )
        conv_id = cur.lastrowid or 1

        # Insert 1 assistant with tool calls (which will be cut out by limit)
        tc_json = json.dumps([{"id": "call_old_1", "type": "function", "function": {"name": "propose_transaction"}}])
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content, tool_calls_json) VALUES (?, 'assistant', '', ?)",
            (conv_id, tc_json),
        )

        # Insert orphan tool response
        meta_tool = json.dumps({"tool_call_id": "call_old_1", "name": "propose_transaction"})
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content, tool_calls_json) VALUES (?, 'tool', '{\"status\": \"draft_created\"}', ?)",
            (conv_id, meta_tool),
        )

        # Insert 45 subsequent user & assistant messages so the assistant is beyond HISTORY_MESSAGE_WINDOW
        for i in range(HISTORY_MESSAGE_WINDOW):
            await db.execute(
                "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', ?)",
                (conv_id, f"連續訊息 #{i}"),
            )
            await db.execute(
                "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'assistant', ?)",
                (conv_id, f"回覆 #{i}"),
            )
        await db.commit()

        spy = SpyMemoryLLM(reply="好的！")
        set_llm_client_override(spy)

        async for _ in stream_agent_chat(db, "最新指令", conversation_id=conv_id):
            pass

        captured = spy.captured_messages
        # First message after system prompt must NEVER be a 'tool' role
        first_non_sys = captured[1]
        assert first_non_sys["role"] in ("user", "assistant")
        assert not any(m["role"] == "tool" and m.get("tool_call_id") == "call_old_1" for m in captured)
