"""Milestone 15F-2 tests: history tool_receipts restoration, Discord debouncer, react_only gate, and AST boundaries."""

from __future__ import annotations

import ast
import asyncio
import json
from collections.abc import AsyncIterator, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import httpx
import pytest
import respx
from app.agent.history import (
    ensure_conversation,
    persist_tool_call_message,
    persist_tool_result_message,
)
from app.agent.react_only import evaluate_discord_react_only
from app.channels.discord.config import get_masked_discord_config, update_discord_config
from app.channels.discord.debounce import (
    BufferedDiscordMessage,
    DiscordMessageDebouncer,
    MergedDiscordBurst,
)
from app.channels.discord.message_handler import handle_discord_message
from app.channels.discord.schemas import DiscordConfigUpdate
from app.core.database import get_db_connection, init_db
from app.llm.base import LLMChunk, LLMResponse, Message
from app.llm.factory import set_llm_client_override
from app.llm.roles import update_model_roles_config
from app.main import app
from app.notifications.service import create_notification
from fastapi.testclient import TestClient

PROXY_BASE = "http://host.docker.internal:4000/v1"


class _SpyLLM:
    """Mock LLM that counts chat() invocations."""

    def __init__(self) -> None:
        self.call_count = 0

    async def chat(
        self,
        messages: Sequence[dict[str, Any] | Message],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
        *,
        max_tokens: int | None = None,
        response_format: dict[str, Any] | None = None,
    ) -> LLMResponse:
        del messages, tools, temperature, max_tokens, response_format
        self.call_count += 1
        return LLMResponse(content="fallback reply")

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


class _DummyTyping:
    async def __aenter__(self) -> None:
        return None

    async def __aexit__(self, *args: object) -> None:
        return None


async def _seed_systemone_decision(db_path: Path) -> None:
    await init_db(db_path)
    async with get_db_connection(db_path) as db:
        cur = await db.execute(
            """
            INSERT INTO llm_providers (name, provider_mode, base_url, api_key_encrypted, default_model, is_active)
            VALUES ('Proxy', 'openai_compatible', ?, '', 'wasat-chat', 1)
            """,
            (PROXY_BASE,),
        )
        pid = int(cur.lastrowid or 1)
        await db.commit()
        await update_model_roles_config(
            db,
            {"chat": {"provider_id": pid, "model": "wasat-chat"}, "decision": {"provider_id": None, "model": "wasat-decision"}},
        )


@pytest.mark.asyncio
async def test_history_conversation_detail_restores_tool_receipts_without_migration(
    isolated_test_env: Path,
) -> None:
    """GET /api/v1/agent/conversations/{id} reconstructs tool_receipts on visible assistant turns cleanly."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        conv_id = await ensure_conversation(db, None, "歷史回執還原", "main")
        await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', '排程跟打卡')", (conv_id,))
        await persist_tool_call_message(
            db,
            conv_id,
            "",
            [
                {"id": "tc_1", "type": "function", "function": {"name": "create_schedule", "arguments": json.dumps({"title": "保險比較"})}},
                {"id": "tc_2", "type": "function", "function": {"name": "log_habit", "arguments": json.dumps({"habit_name": "喝水"})}},
            ],
        )
        await persist_tool_result_message(
            db, conv_id, "tc_1", "create_schedule",
            {"id": 12, "title": "保險比較", "start_at": "2026-12-31T10:00:00", "status": "created"},
        )
        await persist_tool_result_message(
            db, conv_id, "tc_2", "log_habit",
            {"status": "logged", "log": {"habit_name": "喝水", "current_streak": 4}},
        )
        await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (?, 'assistant', '幫你排好囉')", (conv_id,))
        await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', '謝謝')", (conv_id,))
        await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (?, 'assistant', '不客氣')", (conv_id,))
        await db.commit()

    with TestClient(app) as client:
        resp = client.get(f"/api/v1/agent/conversations/{conv_id}")
    assert resp.status_code == 200
    msgs = resp.json()["messages"]
    assert all(m["role"] != "tool" for m in msgs)
    assert len(msgs) == 4
    asst1 = msgs[1]
    assert asst1["content"] == "幫你排好囉"
    assert [r["tool"] for r in asst1["tool_receipts"]] == ["create_schedule", "log_habit"]
    assert all(r["status"] == "ok" for r in asst1["tool_receipts"])
    assert "保險比較" in asst1["tool_receipts"][0]["detail"]
    assert "連續 4" in asst1["tool_receipts"][1]["detail"]
    assert msgs[3]["tool_receipts"] == []


@pytest.mark.asyncio
async def test_discord_debouncer_merges_burst_and_flushes_long_message_immediately() -> None:
    """Rapid 3-message burst merges into 1 callback keeping attachments & first reference; >=120 chars flushes immediately."""
    flushed: list[MergedDiscordBurst] = []

    async def _on_flush(burst: MergedDiscordBurst) -> None:
        flushed.append(burst)

    debouncer = DiscordMessageDebouncer(_on_flush)
    ref_obj = SimpleNamespace(message_id=999)
    m1 = SimpleNamespace(id=1, reference=ref_obj)
    m2 = SimpleNamespace(id=2, reference=None)
    m3 = SimpleNamespace(id=3, reference=None)
    att1, att2 = SimpleNamespace(filename="a.jpg"), SimpleNamespace(filename="b.pdf")

    await debouncer.enqueue(("ch1", "u1"), BufferedDiscordMessage(m1, "欸", []), debounce_ms=40)
    await asyncio.sleep(0.01)
    await debouncer.enqueue(("ch1", "u1"), BufferedDiscordMessage(m2, "剛吃完拉麵", [att1]), debounce_ms=40)
    await asyncio.sleep(0.01)
    await debouncer.enqueue(("ch1", "u1"), BufferedDiscordMessage(m3, "260 現金", [att2]), debounce_ms=40)

    await asyncio.sleep(0.10)
    assert len(flushed) == 1
    assert flushed[0].merged_text == "欸\n剛吃完拉麵\n260 現金"
    assert flushed[0].target_message is m3
    assert flushed[0].reference_message is m1
    assert flushed[0].merged_attachments == [att1, att2]

    # Single >= 120 char message flushes immediately despite 5000ms debounce
    long_msg = SimpleNamespace(id=4, reference=None)
    await debouncer.enqueue(("ch1", "u1"), BufferedDiscordMessage(long_msg, "長" * 125, []), debounce_ms=5000)
    assert len(flushed) == 2
    assert flushed[1].target_message is long_msg
    debouncer.cancel_all()


@pytest.mark.asyncio
async def test_react_only_systemone_whitelist_and_hard_safety_locks(isolated_test_env: Path) -> None:
    """Verify whitelist fallback, System One high/low confidence, and all active-state / syntax hard locks."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        conv_id = await ensure_conversation(db, None, "react test", "main")
        # Heuristic exact whitelist without decision model
        v_gn = await evaluate_discord_react_only(db, conversation_id=conv_id, user_text="晚安")
        assert v_gn.react_only is True and v_gn.emoji == "🌙"
        v_ok = await evaluate_discord_react_only(db, conversation_id=conv_id, user_text="好喔")
        assert v_ok.react_only is True and v_ok.emoji == "👌"

        # Syntax / attachment / reply locks always block react_only
        for blocked_txt, kw in (
            ("好喔？", {}),
            ("好喔 100", {}),
            ("幫我看一下", {}),
            ("好喔", {"has_attachments": True}),
            ("好喔", {"has_reply_prefix": True}),
        ):
            res = await evaluate_discord_react_only(db, conversation_id=conv_id, user_text=blocked_txt, **kw)
            assert res.react_only is False

        # Pending notification lock blocks "好喔"
        await create_notification(db, "proactive", "喝水提醒", "記得喝水")
        assert (await evaluate_discord_react_only(db, conversation_id=conv_id, user_text="好喔")).react_only is False
        await db.execute("DELETE FROM notifications")
        await db.commit()

        # Pending transaction draft lock blocks "好喔"
        await db.execute(
            """
            INSERT INTO transaction_drafts
                (conversation_id, title, amount, currency, tx_type, source_name, destination_name, category, tx_date, status)
            VALUES (?, '拉麵', 260, 'TWD', 'withdrawal', 'Cash', '', '餐飲', '2026-12-30', 'pending')
            """,
            (conv_id,),
        )
        await db.commit()
        assert (await evaluate_discord_react_only(db, conversation_id=conv_id, user_text="好喔")).react_only is False
        await db.execute("DELETE FROM transaction_drafts")
        await db.commit()

    # System One high confidence (0.91) vs low confidence (0.55)
    await _seed_systemone_decision(isolated_test_env)
    with respx.mock(assert_all_called=True) as mock:
        route = mock.post(f"{PROXY_BASE}/systemone").mock(
            side_effect=[
                httpx.Response(200, json={"answers": {"should_react_only": {"noul": 0.91}, "reaction_emoji": {"choice": "moon"}}}),
                httpx.Response(200, json={"answers": {"should_react_only": {"noul": 0.55}, "reaction_emoji": {"choice": "moon"}}}),
            ]
        )
        async with get_db_connection(isolated_test_env) as db:
            conv_id = await ensure_conversation(db, None, "sysone react", "main")
            hi = await evaluate_discord_react_only(db, conversation_id=conv_id, user_text="掰掰明天見")
            lo = await evaluate_discord_react_only(db, conversation_id=conv_id, user_text="掰掰明天見")
        assert route.call_count == 2
        assert hi.react_only is True and hi.emoji == "🌙" and hi.source == "systemone"
        assert lo.react_only is False


@pytest.mark.asyncio
async def test_handle_discord_message_react_only_skips_llm_and_persists_user_msg(
    isolated_test_env: Path,
) -> None:
    """When react_only hits, Discord handler adds emoji reaction, saves user message, and makes 0 LLM calls."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        await update_discord_config(
            db,
            DiscordConfigUpdate(
                enabled=True, allowed_user_id="4242", chat_channel_id="8888",
                debounce_ms=3500, react_only_enabled=True,
            ),
        )
        masked = await get_masked_discord_config(db)
        assert masked.debounce_ms == 3500 and masked.react_only_enabled is True

    spy = _SpyLLM()
    set_llm_client_override(spy)

    bot_user = SimpleNamespace(id=100)
    client = SimpleNamespace(user=bot_user)
    channel = SimpleNamespace(id=8888, type="text", typing=lambda: _DummyTyping(), send=AsyncMock())
    message = SimpleNamespace(
        id=501, author=SimpleNamespace(id=4242), channel=channel,
        content="晚安", mentions=[], attachments=[], reference=None,
        add_reaction=AsyncMock(), reply=AsyncMock(),
    )

    await handle_discord_message(client, message)

    message.add_reaction.assert_awaited_once_with("🌙")
    message.reply.assert_not_awaited()
    assert spy.call_count == 0
    async with get_db_connection(isolated_test_env) as db:
        row = await (await db.execute("SELECT role, content FROM messages ORDER BY id DESC LIMIT 1")).fetchone()
    assert row is not None and row["role"] == "user" and row["content"] == "晚安"


def test_ast_dependency_boundaries_and_forbidden_strings() -> None:
    """Verify channels/ never imports decision/ and agent/ never mentions the forbidden consolidation string."""
    app_root = Path(__file__).resolve().parents[1] / "app"
    for py_file in (app_root / "channels").rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith("app.decision"), f"Forbidden import in {py_file}"
            elif isinstance(node, ast.Import):
                assert all(not a.name.startswith("app.decision") for a in node.names)

    forbidden = "memory_" + "consolidation"
    for py_file in (app_root / "agent").glob("*.py"):
        assert forbidden not in py_file.read_text(encoding="utf-8"), f"Forbidden string in {py_file.name}"
