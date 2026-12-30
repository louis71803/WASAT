"""Milestone 15F-1 tests: inner tool memos, history compression, elapsed gap, Anti-Slop, and tool_receipts."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from app.agent.context_blocks import CORE_TOOL_SAFETY_GUARD_MD
from app.agent.history import (
    ensure_conversation,
    load_history_messages,
    persist_tool_call_message,
    persist_tool_result_message,
)
from app.agent.history_compress import MAX_COMPRESSED_TOOL_CHARS, describe_elapsed_gap
from app.agent.loop import run_agent_chat_sync, stream_agent_chat
from app.agent.persona import build_system_prompt
from app.agent.persona_presets import CASTOR_SOUL_MD, POLLUX_SOUL_MD
from app.agent.tool_receipts import (
    ToolReceipt,
    build_tool_receipt,
    format_tool_result_for_llm,
)
from app.core.database import get_db_connection, init_db
from app.habits.schemas import HabitCreate
from app.habits.service import create_habit
from app.llm.base import LLMChunk, LLMResponse, Message, ToolCall
from app.llm.factory import set_llm_client_override


class _ScriptedLLM:
    """Deterministic mock LLM recording every message list sent to chat()."""

    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = list(responses)
        self.calls: list[list[dict[str, Any]]] = []

    async def chat(
        self,
        messages: Sequence[dict[str, Any] | Message],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
        *,
        max_tokens: int | None = None,
        response_format: dict[str, Any] | None = None,
    ) -> LLMResponse:
        del tools, temperature, max_tokens, response_format
        self.calls.append([m.to_payload() if isinstance(m, Message) else dict(m) for m in messages])
        return self._responses.pop(0) if self._responses else LLMResponse(content="ok")

    async def stream_chat(
        self,
        messages: Sequence[dict[str, Any] | Message],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[LLMChunk]:
        del messages, tools, temperature
        if False:
            yield LLMChunk()

    async def test_connection(self) -> tuple[bool, str]:
        return True, "ok"


def test_format_tool_result_inner_memo_and_query_preservation() -> None:
    """Write tools become natural inner memos preserving warnings/errors; query tools keep all raw facts."""
    sched_raw = json.dumps({
        "id": 18, "kind": "schedule", "title": "保險比較",
        "start_at": "2026-12-31T10:00:00", "status": "created", "synced_providers": ["google"],
    }, ensure_ascii=False)
    sched_memo = format_tool_result_for_llm("create_schedule", {"title": "保險比較"}, sched_raw)
    assert sched_memo.startswith("[內部動作備忘 · create_schedule]")
    assert "保險比較" in sched_memo and "ID #18" in sched_memo
    assert "synced_providers" not in sched_memo

    habit_raw = json.dumps({
        "status": "logged",
        "log": {"id": 5, "habit_name": "喝水", "count": 1, "current_streak": 7},
    }, ensure_ascii=False)
    habit_memo = format_tool_result_for_llm("log_habit", {"habit_name": "喝水"}, habit_raw)
    assert habit_memo.startswith("[內部動作備忘 · log_habit]")
    assert "喝水" in habit_memo and "連續 7" in habit_memo

    warn_draft_raw = json.dumps({
        "status": "draft_created",
        "draft": {
            "id": 9, "title": "晚餐拉麵", "amount": 260, "currency": "JPY",
            "is_valid": False, "validation_warnings": ["帳戶 Cash 不存在"],
        },
    }, ensure_ascii=False)
    warn_memo = format_tool_result_for_llm("propose_transaction", {}, warn_draft_raw)
    assert "校驗警告" in warn_memo and "帳戶 Cash 不存在" in warn_memo

    err_raw = json.dumps({"error": "找不到 ID 為 99 的排程"}, ensure_ascii=False)
    err_memo = format_tool_result_for_llm("delete_schedule", {"item_id": 99}, err_raw)
    assert "未完成" in err_memo and "找不到 ID 為 99 的排程" in err_memo

    # Query tools must keep every ID, amount, and plan_token intact
    list_raw = json.dumps({
        "count": 2,
        "items": [
            {"id": 101, "title": "開會", "start_at": "2026-12-30T14:00:00"},
            {"id": 102, "title": "買菜", "start_at": "2026-12-30T18:00:00"},
        ],
    }, ensure_ascii=False)
    list_out = format_tool_result_for_llm("list_schedules", {}, list_raw)
    assert list_raw in list_out and "101" in list_out and "102" in list_out
    assert build_tool_receipt("list_schedules", {}, list_raw) is None

    fin_raw = json.dumps({"range_type": "month", "currency": "TWD", "month_spent": 12345}, ensure_ascii=False)
    assert fin_raw in format_tool_result_for_llm("query_finance", {}, fin_raw)
    assert build_tool_receipt("query_finance", {}, fin_raw) is None

    forget_raw = json.dumps({"plan_token": "tok_xyz_999", "affected_total": 3}, ensure_ascii=False)
    assert format_tool_result_for_llm("plan_forget_memory", {}, forget_raw) == forget_raw
    assert build_tool_receipt("plan_forget_memory", {}, forget_raw) is None


@pytest.mark.asyncio
async def test_historical_tool_compression_preserves_pairing_and_recent_two_turns(
    isolated_test_env: Path,
) -> None:
    """Oldest 2 of 4 tool turns compress to single-line memos while recent 2 and all tool_call_ids stay intact."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        conv_id = await ensure_conversation(db, None, "壓縮測試", "web")
        payloads = [
            ("call_1", "propose_transaction", {
                "status": "draft_created",
                "draft": {"id": 1, "title": "晚餐拉麵", "amount": 260, "currency": "TWD", "notes": "x" * 300},
            }),
            ("call_2", "list_schedules", {
                "count": 5,
                "items": [{"id": i, "title": f"行程項目_{i}", "description": "d" * 80} for i in range(5)],
            }),
            ("call_3", "list_recent_transactions", {
                "count": 2,
                "transactions": [{"tx_id": "tx_keep_77", "title": "拿鐵", "amount": 135, "currency": "TWD"}],
            }),
            ("call_4", "list_schedules", {
                "count": 1,
                "items": [{"id": 888, "title": "最近行程保留ID", "start_at": "2026-12-31T09:00:00"}],
            }),
        ]
        for call_id, name, data in payloads:
            await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', 'hi')", (conv_id,))
            await persist_tool_call_message(
                db, conv_id, "", [{"id": call_id, "type": "function", "function": {"name": name, "arguments": "{}"}}]
            )
            await persist_tool_result_message(db, conv_id, call_id, name, data)
            await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (?, 'assistant', 'done')", (conv_id,))
        await db.commit()

        loaded = await load_history_messages(db, conv_id, limit=40)
        tool_msgs = [m for m in loaded if m["role"] == "tool"]
        asst_tc_ids = [
            tc["id"] for m in loaded if m["role"] == "assistant" and m.get("tool_calls") for tc in m["tool_calls"]
        ]
        assert [m["tool_call_id"] for m in tool_msgs] == ["call_1", "call_2", "call_3", "call_4"]
        assert asst_tc_ids == ["call_1", "call_2", "call_3", "call_4"]

        # Earliest 2 turns compressed into single-line <= 120-char memos
        assert tool_msgs[0]["content"].startswith("[早期工具備忘 · propose_transaction]")
        assert "晚餐拉麵" in tool_msgs[0]["content"] and len(tool_msgs[0]["content"]) <= MAX_COMPRESSED_TOOL_CHARS
        assert "\n" not in tool_msgs[0]["content"]
        assert tool_msgs[1]["content"].startswith("[早期工具備忘 · list_schedules]")
        assert "共 5 筆" in tool_msgs[1]["content"] and len(tool_msgs[1]["content"]) <= MAX_COMPRESSED_TOOL_CHARS

        # Recent 2 turns keep full raw details for follow-up edits
        assert "tx_keep_77" in tool_msgs[2]["content"]
        assert "888" in tool_msgs[3]["content"] and "最近行程保留ID" in tool_msgs[3]["content"]

        # Original SQLite row stays unmodified
        row0 = await (
            await db.execute("SELECT content FROM messages WHERE conversation_id = ? AND role = 'tool' ORDER BY id ASC LIMIT 1", (conv_id,))
        ).fetchone()
        assert row0 is not None and "x" * 100 in str(row0["content"])


@pytest.mark.asyncio
async def test_elapsed_gap_descriptions_and_system_prompt_injection(isolated_test_env: Path) -> None:
    """Verify 4 elapsed gap scenarios and Conversation Pace injection in build_system_prompt."""
    now_utc = datetime(2026, 12, 30, 7, 0, 0, tzinfo=UTC)  # 15:00 Asia/Taipei
    first = describe_elapsed_gap(None, now_utc, "Asia/Taipei")
    hot = describe_elapsed_gap((now_utc - timedelta(minutes=2)).strftime("%Y-%m-%d %H:%M:%S"), now_utc, "Asia/Taipei")
    mid = describe_elapsed_gap((now_utc - timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S"), now_utc, "Asia/Taipei")
    long_gap = describe_elapsed_gap((now_utc - timedelta(hours=8)).strftime("%Y-%m-%d %H:%M:%S"), now_utc, "Asia/Taipei")

    assert "今日首次開口" in first
    assert "連續熱聊中" in hot and "2 分鐘" in hot
    assert "中間休息了一陣子" in mid and "2.0 小時" in mid
    assert "跨時段回來了" in long_gap and "8 小時" in long_gap

    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        prompt = await build_system_prompt(db, now_utc=now_utc, elapsed_gap_hint=mid)
    assert f"- Conversation Pace: {mid}" in prompt


@pytest.mark.asyncio
async def test_system_prompt_anti_slop_and_hitl_guard_preserved(isolated_test_env: Path) -> None:
    """System prompt includes Anti-Slop, post-tool bubble pacing, twin examples, and intact HITL guard."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        prompt = await build_system_prompt(db)

    assert "Natural Speech & Anti-Slop Rules" in prompt
    assert "如有其他需要請隨時告訴我" in prompt
    assert "不論是一般閒聊，還是剛幫使用者記帳" in prompt
    assert "For casual chat" not in prompt
    assert "Core Accounting Rules (Max 2-Turn HITL Confirmation)" in prompt
    assert "NEVER record a transaction directly into Firefly III without user confirmation." in prompt
    assert "propose_transaction" in CORE_TOOL_SAFETY_GUARD_MD
    assert "工具後自然口語範例" in CASTOR_SOUL_MD
    assert "工具後自然口語範例" in POLLUX_SOUL_MD


@pytest.mark.asyncio
async def test_e2e_sse_tool_receipts_and_query_silence(isolated_test_env: Path) -> None:
    """Write tools emit SSE event: tool_receipts & ChatResponse.tool_receipts; read tools emit none."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        await create_habit(db, HabitCreate(name="每日閱讀", target_per_day=1, unit="次"))
        mock_write = _ScriptedLLM([
            LLMResponse(tool_calls=[
                ToolCall(id="c_sched", name="create_schedule", arguments_json=json.dumps(
                    {"title": "保險比較", "start_at": "2026-12-31T10:00:00", "kind": "schedule"}, ensure_ascii=False
                )),
                ToolCall(id="c_habit", name="log_habit", arguments_json=json.dumps(
                    {"habit_name": "每日閱讀", "count": 1}, ensure_ascii=False
                )),
            ]),
            LLMResponse(content="明天十點排好囉，閱讀也幫你打完卡了！"),
        ])
        set_llm_client_override(mock_write)

        frames: list[tuple[str, dict[str, Any]]] = []
        async for raw in stream_agent_chat(db, "幫我排明天十點保險比較，順便打卡閱讀"):
            lines = [ln for ln in raw.strip().split("\n") if ln]
            frames.append((lines[0].replace("event: ", ""), json.loads(lines[1].replace("data: ", ""))))

        ev_names = [name for name, _ in frames]
        assert "tool_receipts" in ev_names
        assert ev_names.index("tool_receipts") < ev_names.index("done")
        receipts_payload = dict(frames)["tool_receipts"]["receipts"]
        assert [r["tool"] for r in receipts_payload] == ["create_schedule", "log_habit"]
        assert all(r["status"] == "ok" for r in receipts_payload)
        assert dict(frames)["done"]["tool_receipts"] == receipts_payload

        # LLM second step saw natural inner memos rather than raw JSON dumps
        second_call_tools = [m for m in mock_write.calls[1] if m["role"] == "tool"]
        assert second_call_tools[0]["content"].startswith("[內部動作備忘 · create_schedule]")
        assert second_call_tools[1]["content"].startswith("[內部動作備忘 · log_habit]")

        # Sync wrapper also populates ChatResponse.tool_receipts; read-only tool yields []
        mock_sync = _ScriptedLLM([
            LLMResponse(tool_calls=[
                ToolCall(id="c_s2", name="create_schedule", arguments_json=json.dumps({"title": "買咖啡"}, ensure_ascii=False)),
            ]),
            LLMResponse(content="幫你記著買咖啡囉。"),
            LLMResponse(tool_calls=[ToolCall(id="c_q1", name="list_schedules", arguments_json="{}")]),
            LLMResponse(content="目前有兩件事喔。"),
        ])
        set_llm_client_override(mock_sync)
        res_write = await run_agent_chat_sync(db, "提醒我買咖啡")
        assert len(res_write.tool_receipts) == 1
        assert isinstance(res_write.tool_receipts[0], ToolReceipt)
        assert res_write.tool_receipts[0].label == "已新增排程/待辦"

        res_query = await run_agent_chat_sync(db, "今天有什麼安排？", conversation_id=res_write.conversation_id)
        assert res_query.tool_receipts == []
