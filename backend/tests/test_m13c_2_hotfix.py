"""Milestone 13C.2 (v0.10.2) regression tests for BUG-018, BUG-019, and BUG-020."""

import ast
import json
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
import respx
from app.agent.tools import dispatch_agent_tool
from app.channels.discord.config import update_discord_config
from app.channels.discord.manager import discord_bot_manager
from app.channels.discord.message_handler import handle_discord_raw_reaction_add
from app.channels.discord.notify_dispatch import (
    lookup_bot_message,
    lookup_notify_message,
)
from app.channels.discord.schemas import DiscordConfigUpdate
from app.core.database import get_db_connection, init_db
from app.core.events import ProactiveMessageEvent, event_bus
from app.cubic_gateway.hub import CubicHub
from app.llm.base import LLMResponse
from app.llm.factory import set_llm_client_override
from app.main import app
from app.notifications.service import create_notification
from app.presence.config import update_break_config
from app.presence.engine import presence_engine
from app.presence.schemas import BreakConfigUpdate, PresenceHeartbeatRequest
from app.proactive.break_bridge import bind_break_bridge_event_bus
from app.proactive.schemas import ProactiveConfigUpdate, ProactiveRuleCreate
from app.proactive.service import (
    create_proactive_rule,
    trigger_proactive_rule,
    update_proactive_config,
)
from fastapi.testclient import TestClient

WASAT_ROOT = Path(__file__).resolve().parents[2]
MOCK_FIREFLY = "http://mock-firefly.local"


class _CountingMockLLM:
    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.calls = 0

    async def chat(
        self,
        messages: list[dict[str, object]],
        tools: object = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        self.calls += 1
        return LLMResponse(content=self.reply, tool_calls=[], model="mock-worker")


@pytest.mark.asyncio
async def test_bug018_proactive_desk_guard_checks_host_presence(isolated_test_env: Path) -> None:
    """BUG-018: desk_only rule skips on away/idle when presence enabled, allows when active."""
    await init_db(isolated_test_env)
    mock_llm = _CountingMockLLM("起來伸展喝口水吧！")
    set_llm_client_override(mock_llm)
    now = datetime(2026, 12, 18, 7, 0, 0, tzinfo=UTC)  # 15:00 Asia/Taipei

    async with get_db_connection(isolated_test_env) as db:
        await update_proactive_config(db, ProactiveConfigUpdate(proactive_enabled=True))
        await update_break_config(db, BreakConfigUpdate(presence_host_enabled=True, break_idle_pause_sec=120))
        rule = await create_proactive_rule(
            db,
            ProactiveRuleCreate(
                name="喝水與伸展提醒",
                rule_type="hydration",
                trigger_type="interval",
                interval_minutes=90,
                enabled=True,
                desk_only=True,
            ),
        )

        # 1. No fresh heartbeat -> away -> silent skip, ZERO LLM calls, ZERO notifications
        res_away = await trigger_proactive_rule(db, rule.id, force=False, now_utc=now)
        assert res_away is not None and res_away.status == "skipped"
        assert res_away.skipped_reason == "user_away_from_desk"
        assert mock_llm.calls == 0
        cnt_row = await (await db.execute("SELECT COUNT(*) AS cnt FROM notifications")).fetchone()
        assert cnt_row is not None and int(cnt_row["cnt"]) == 0

        # 2. Fresh heartbeat with idle_sec >= 120 -> idle -> silent skip
        presence_engine.record_heartbeat(
            PresenceHeartbeatRequest(device_id="pc", os_type="windows", idle_sec=180, is_fullscreen=False),
            now_utc=now - timedelta(seconds=10),
        )
        res_idle = await trigger_proactive_rule(db, rule.id, force=False, now_utc=now)
        assert res_idle is not None and res_idle.status == "skipped"
        assert res_idle.skipped_reason == "user_idle_from_desk"
        assert mock_llm.calls == 0

        # 3. Fresh active heartbeat -> allowed & triggers normally
        presence_engine.record_heartbeat(
            PresenceHeartbeatRequest(device_id="pc", os_type="windows", idle_sec=5, is_fullscreen=False),
            now_utc=now - timedelta(seconds=5),
        )
        res_ok = await trigger_proactive_rule(db, rule.id, force=False, now_utc=now)
        assert res_ok is not None and res_ok.status == "triggered"
        assert res_ok.notification_id is not None and res_ok.conversation_id is not None
        assert mock_llm.calls == 1


@pytest.mark.asyncio
async def test_bug019_break_bridge_discord_split_and_emoji_ack(isolated_test_env: Path) -> None:
    """BUG-019: BreakTriggeredEvent personifies to daily thread, splits #notify/#chat, and acks via emoji."""
    await init_db(isolated_test_env)
    mock_llm = _CountingMockLLM("眼睛看螢幕好久啦！|||快眨眨眼看遠方 20 秒休息一下～")
    set_llm_client_override(mock_llm)

    @asynccontextmanager
    async def _db_ctx():
        async with get_db_connection(isolated_test_env) as conn:
            yield conn

    # Wire EventBus subscribers: break_bridge, presence_engine, cubic_hub, discord_bot_manager
    bind_break_bridge_event_bus(event_bus, db_factory=_db_ctx)
    presence_engine.bind_event_bus(event_bus, db_factory=_db_ctx)
    hub = CubicHub()
    hub.bind_event_bus(event_bus)

    proactive_events: list[ProactiveMessageEvent] = []

    async def _capture_proactive(ev: ProactiveMessageEvent) -> None:
        proactive_events.append(ev)

    event_bus.subscribe(ProactiveMessageEvent, _capture_proactive)

    notify_sent: list[str] = []
    chat_sent: list[str] = []

    async def _fake_notify_send(text: str) -> SimpleNamespace:
        notify_sent.append(text)
        return SimpleNamespace(id=5000 + len(notify_sent))

    async def _fake_chat_send(text: str) -> SimpleNamespace:
        chat_sent.append(text)
        return SimpleNamespace(id=6000 + len(chat_sent))

    notify_ch = MagicMock(id=2002, name="notify")
    notify_ch.send = AsyncMock(side_effect=_fake_notify_send)
    chat_ch = MagicMock(id=3003, name="chat")
    chat_ch.send = AsyncMock(side_effect=_fake_chat_send)

    fake_client = MagicMock()
    fake_client.is_ready.return_value = True
    fake_client.user = SimpleNamespace(id=9999)
    fake_client.get_channel.side_effect = lambda cid: notify_ch if cid == 2002 else (chat_ch if cid == 3003 else None)

    discord_bot_manager._client = fake_client
    discord_bot_manager._task = MagicMock()
    discord_bot_manager._task.done.return_value = False
    discord_bot_manager.bind_event_bus()

    async with get_db_connection(isolated_test_env) as db:
        # Seed an old archived thread so we verify break_bridge writes ONLY to today's active main thread
        await db.execute("INSERT INTO conversations (id, title, channel, is_archived) VALUES (1, '歷史舊串', 'web', 1)")
        await update_break_config(db, BreakConfigUpdate(break_engine_enabled=True, break_notify_discord=True))
        await update_discord_config(
            db,
            DiscordConfigUpdate(
                enabled=True,
                allowed_user_id="1001",
                notify_channel_id="2002",
                chat_channel_id="3003",
            ),
        )
        active_brk = await presence_engine.trigger_break(db, "micro")
        await presence_engine.wait_pending_events()

    assert active_brk.notification_id is not None
    assert hub.state_machine.current_state == "BREAK_COMPANION"
    assert mock_llm.calls == 1
    assert len(proactive_events) == 1
    ev = proactive_events[0]
    assert ev.notification_id == active_brk.notification_id
    assert ev.conversation_id is not None and ev.conversation_id != 1
    assert ev.message_id is not None

    # Verify #notify received strictly a single-line title and #chat received split bubbles
    assert len(notify_sent) == 1
    assert notify_sent[0] == f"✨ **{active_brk.title}**"
    assert "\n" not in notify_sent[0]
    assert lookup_notify_message(5001) == (active_brk.notification_id, active_brk.title)

    assert chat_sent == ["眼睛看螢幕好久啦！", "快眨眨眼看遠方 20 秒休息一下～"]
    assert lookup_bot_message(6001) is not None

    # Verify message written to today's shared channel='main' conversation
    async with get_db_connection(isolated_test_env) as db:
        conv_row = await (
            await db.execute("SELECT channel, is_archived FROM conversations WHERE id = ?", (ev.conversation_id,))
        ).fetchone()
        assert conv_row is not None and conv_row["channel"] == "main" and int(conv_row["is_archived"]) == 0

    # Positive emoji 👍 on #notify message -> acks notification as done, writes signal, ends BREAK_COMPANION -> IDLE
    ok_pos = await handle_discord_raw_reaction_add(
        fake_client, SimpleNamespace(user_id=1001, message_id=5001, emoji="👍")
    )
    assert ok_pos is True
    assert presence_engine.active_break is None
    assert hub.state_machine.current_state == "IDLE"

    async with get_db_connection(isolated_test_env) as db:
        n_row = await (
            await db.execute("SELECT status, ack_channel FROM notifications WHERE id = ?", (active_brk.notification_id,))
        ).fetchone()
        assert n_row is not None and n_row["status"] == "done" and n_row["ack_channel"] == "discord"

        # Negative emoji ❌ on another #notify message -> marks notification dismissed
        n2 = await create_notification(db, "proactive", "喝水提醒", "喝水囉")
        await event_bus.publish(
            ProactiveMessageEvent(rule_id=2, rule_name="喝水提醒", notification_id=n2.id, content="起來喝杯水吧！")
        )

    ok_neg = await handle_discord_raw_reaction_add(
        fake_client, SimpleNamespace(user_id=1001, message_id=5002, emoji="❌")
    )
    assert ok_neg is True
    async with get_db_connection(isolated_test_env) as db:
        n2_row = await (
            await db.execute("SELECT status, ack_channel FROM notifications WHERE id = ?", (n2.id,))
        ).fetchone()
        assert n2_row is not None and n2_row["status"] == "dismissed" and n2_row["ack_channel"] == "discord"
        sig_cnt = await (await db.execute("SELECT COUNT(*) AS cnt FROM interaction_signals")).fetchone()
        assert sig_cnt is not None and int(sig_cnt["cnt"]) == 2


@pytest.mark.asyncio
async def test_bug020_firefly_update_rest_and_agent_tools(isolated_test_env: Path) -> None:
    """BUG-020: PATCH /finance/transactions/{tx_id}, Agent update_transaction, and list_recent_transactions."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('firefly_base_url', ?, 0)",
            (MOCK_FIREFLY,),
        )
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('firefly_api_token', 'fake-pat', 0)"
        )
        await db.commit()

    stored_split: dict[str, object] = {
        "transaction_journal_id": "9043",
        "type": "withdrawal",
        "date": "2026-12-18T12:00:00+08:00",
        "amount": "85.00",
        "description": "超能蛋白",
        "source_name": "郵局",
        "destination_name": "超商",
        "category_name": "飲品",
        "currency_code": "TWD",
        "tags": [],
        "notes": "運動後補充",
    }
    captured_puts: list[dict[str, object]] = []

    def _get_tx_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": {"id": "3043", "attributes": {"transactions": [dict(stored_split)]}}})

    def _put_tx_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        captured_puts.append(body)
        updated_split = body["transactions"][0]
        stored_split.update(updated_split)
        return httpx.Response(200, json={"data": {"id": "3043", "attributes": {"transactions": [dict(stored_split)]}}})

    with respx.mock(base_url=MOCK_FIREFLY) as mock:
        mock.get("/api/v1/transactions/3043").mock(side_effect=_get_tx_handler)
        mock.put("/api/v1/transactions/3043").mock(side_effect=_put_tx_handler)
        mock.get("/api/v1/transactions/99999").mock(return_value=httpx.Response(404, json={"message": "Not found"}))
        mock.get("/api/v1/transactions").mock(
            return_value=httpx.Response(
                200,
                json={"data": [{"id": "3043", "attributes": {"transactions": [dict(stored_split)]}}]},
            )
        )

        # 1. REST PATCH updates only tags while preserving all original split fields
        with TestClient(app) as client:
            patch_res = client.patch("/api/v1/finance/transactions/3043", json={"tags": ["Needs"]})
            assert patch_res.status_code == 200
            body = patch_res.json()
            assert body["id"] == "3043"
            assert body["title"] == "超能蛋白"
            assert body["amount"] == 85.0
            assert body["source_name"] == "郵局"
            assert body["category"] == "飲品"
            assert body["tags"] == ["Needs"]

            not_found_res = client.patch("/api/v1/finance/transactions/99999", json={"tags": ["Needs"]})
            assert not_found_res.status_code == 404

        assert len(captured_puts) == 1
        sent_split = captured_puts[0]["transactions"][0]  # type: ignore[index]
        assert sent_split["transaction_journal_id"] == "9043"
        assert sent_split["description"] == "超能蛋白"
        assert sent_split["amount"] == "85.00"
        assert sent_split["source_name"] == "郵局"
        assert sent_split["category_name"] == "飲品"
        assert sent_split["notes"] == "運動後補充"
        assert sent_split["tags"] == ["Needs"]

        # 2. Agent tools: list_recent_transactions + update_transaction (including string tags coercion)
        async with get_db_connection(isolated_test_env) as db:
            list_out = await dispatch_agent_tool(db, "list_recent_transactions", {"limit": 5})
            assert list_out.data["count"] == 1
            first_tx = list_out.data["transactions"][0]
            assert first_tx["tx_id"] == "3043"
            assert first_tx["title"] == "超能蛋白"
            assert first_tx["tags"] == []

            upd_out = await dispatch_agent_tool(
                db,
                "update_transaction",
                {"tx_id": "3043", "tags": "Needs, 健身"},
            )
            assert upd_out.data["status"] == "updated"
            tx = upd_out.data["transaction"]
            assert tx["tags"] == ["Needs", "健身"]
            assert tx["title"] == "超能蛋白"
            assert tx["amount"] == 85.0
            assert tx["source_name"] == "郵局"
            assert tx["category"] == "飲品"


def test_m13c2_module_dependency_boundaries() -> None:
    """Verify presence/ never imports proactive/agent/llm and channels/ never imports presence/proactive."""
    def _imports_in_dir(directory: Path) -> set[str]:
        found: set[str] = set()
        for py_file in directory.rglob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    found.update(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    found.add(node.module)
        return found

    presence_imports = _imports_in_dir(WASAT_ROOT / "backend" / "app" / "presence")
    discord_imports = _imports_in_dir(WASAT_ROOT / "backend" / "app" / "channels" / "discord")
    assert not any(i.startswith(("app.proactive", "app.agent", "app.llm", "app.channels")) for i in presence_imports)
    assert not any(i.startswith(("app.presence", "app.proactive", "app.cubic_gateway")) for i in discord_imports)
