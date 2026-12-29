"""Milestone 15E.2 (v0.18.2) regression tests for Web-only/Discord stability, timeouts, and Google pull."""

import ast
import json
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
import respx
from app.agent.loop import stream_agent_chat
from app.channels.discord.config import update_discord_config
from app.channels.discord.manager import discord_bot_manager
from app.channels.discord.schemas import DiscordConfigUpdate
from app.core.database import get_db_connection, init_db
from app.core.events import (
    NotificationAckedEvent,
    PomodoroUpdatedEvent,
    ProactiveMessageEvent,
    event_bus,
)
from app.cubic_gateway.hub import CubicHub
from app.integrations.google.oauth_base import get_google_runtime_config
from app.integrations.google.pull_service import pull_google_tasks_incremental
from app.llm.base import LLMResponse
from app.llm.factory import get_llm_client_for_role, set_llm_client_override
from app.presence.config import update_break_config
from app.presence.engine import presence_engine
from app.presence.schemas import BreakConfigUpdate
from app.proactive.break_bridge import bind_break_bridge_event_bus
from app.scheduler.schemas import ScheduleItemCreate
from app.scheduler.service import create_schedule_item, get_schedule_item

WASAT_ROOT = Path(__file__).resolve().parents[2]


class _StaticWorkerLLM:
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


class _TimeoutChatLLM:
    async def chat(
        self,
        messages: list[dict[str, object]],
        tools: object = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        raise TimeoutError("upstream reasoning model timed out")


@pytest.mark.asyncio
async def test_web_only_break_bridge_personifies_without_discord_push(isolated_test_env: Path) -> None:
    """When break_notify_discord=False, break_bridge still personifies for Web while silencing Discord."""
    await init_db(isolated_test_env)
    mock_llm = _StaticWorkerLLM("看螢幕辛苦啦！|||先喝口水休息 20 秒吧～")
    set_llm_client_override(mock_llm)

    @asynccontextmanager
    async def _db_ctx():
        async with get_db_connection(isolated_test_env) as conn:
            yield conn

    bind_break_bridge_event_bus(event_bus, db_factory=_db_ctx)
    presence_engine.bind_event_bus(event_bus, db_factory=_db_ctx)

    captured: list[ProactiveMessageEvent] = []

    async def _on_proactive(ev: ProactiveMessageEvent) -> None:
        captured.append(ev)

    event_bus.subscribe(ProactiveMessageEvent, _on_proactive)

    notify_ch = MagicMock(id=2002, name="notify")
    notify_ch.send = AsyncMock(return_value=SimpleNamespace(id=9101))
    fake_client = MagicMock()
    fake_client.is_ready.return_value = True
    fake_client.user = SimpleNamespace(id=9999)
    fake_client.get_channel.return_value = notify_ch

    discord_bot_manager._client = fake_client
    discord_bot_manager._task = MagicMock()
    discord_bot_manager._task.done.return_value = False
    discord_bot_manager.bind_event_bus()

    try:
        async with get_db_connection(isolated_test_env) as db:
            await update_break_config(db, BreakConfigUpdate(break_engine_enabled=True, break_notify_discord=False))
            await update_discord_config(
                db,
                DiscordConfigUpdate(enabled=True, allowed_user_id="1001", notify_channel_id="2002"),
            )
            brk = await presence_engine.trigger_break(db, "micro")
            await presence_engine.wait_pending_events()

            assert mock_llm.calls == 1
            assert len(captured) == 1
            assert captured[0].discord_push is False
            assert captured[0].conversation_id is not None
            assert notify_ch.send.await_count == 0

            n_row = await (
                await db.execute("SELECT message FROM notifications WHERE id = ?", (brk.notification_id,))
            ).fetchone()
            assert n_row is not None and "先喝口水休息 20 秒吧" in str(n_row["message"])
    finally:
        discord_bot_manager._client = None
        discord_bot_manager._task = None


@pytest.mark.asyncio
async def test_cubic_hub_preserves_agent_notify_across_pomodoro_ticks_and_restores(
    isolated_test_env: Path,
) -> None:
    """Pomodoro 1s ticks must not clobber an active AGENT_NOTIFY TTL popup and must restore POMODORO on ack."""
    await init_db(isolated_test_env)
    hub = CubicHub()
    hub.bind_event_bus(event_bus)

    await event_bus.publish(
        PomodoroUpdatedEvent(
            task_title="專注寫碼",
            remaining_sec=1200,
            total_sec=1500,
            progress_pct=20,
            status="running",
        )
    )
    assert hub.state_machine.current_state == "POMODORO"

    await event_bus.publish(
        ProactiveMessageEvent(
            rule_id=1,
            rule_name="排程提醒",
            notification_id=88,
            content="該準備下午的會議囉！",
            avatar_mood="happy",
        )
    )
    assert hub.state_machine.current_state == "AGENT_NOTIFY"

    # 1-second Pomodoro tick arrives while AGENT_NOTIFY TTL (15s) is still active
    await event_bus.publish(
        PomodoroUpdatedEvent(
            task_title="專注寫碼",
            remaining_sec=1199,
            total_sec=1500,
            progress_pct=20,
            status="running",
        )
    )
    assert hub.state_machine.current_state == "AGENT_NOTIFY"
    assert hub.state_machine.last_pomodoro_payload["remaining_sec"] == 1199

    # User acknowledges notification -> terminal smoothly returns to ongoing POMODORO
    await event_bus.publish(
        NotificationAckedEvent(notification_id=88, status="done", channel="web", source_type="reminder")
    )
    assert hub.state_machine.current_state == "POMODORO"
    assert hub.state_machine.last_pomodoro_payload["remaining_sec"] == 1199


@pytest.mark.asyncio
async def test_chat_role_timeout_90s_and_stream_timeout_always_emits_done(isolated_test_env: Path) -> None:
    """Primary chat role gets 90s timeout for reasoning models, and stream errors still emit event: done."""
    await init_db(isolated_test_env)
    set_llm_client_override(None)
    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            """
            INSERT INTO llm_providers (name, provider_mode, base_url, api_key_encrypted, default_model, is_active)
            VALUES ('LocalTest', 'openai_compatible', 'http://localhost:11434/v1', '', 'reasoning-chat', 1)
            """
        )
        await db.commit()
        chat_client = await get_llm_client_for_role(db, "chat")
        worker_client = await get_llm_client_for_role(db, "worker")
        assert getattr(chat_client, "timeout", None) == 90.0
        assert getattr(worker_client, "timeout", None) == 60.0

        set_llm_client_override(_TimeoutChatLLM())
        frames: list[tuple[str, dict[str, object]]] = []
        async for raw in stream_agent_chat(db, user_message="測試逾時保護", channel="web"):
            lines = [ln for ln in raw.strip().splitlines() if ln]
            if len(lines) >= 2:
                ev = lines[0].replace("event:", "").strip()
                data = json.loads(lines[1].replace("data:", "").strip())
                frames.append((ev, data))

    event_names = [ev for ev, _ in frames]
    assert "meta" in event_names
    assert "text_delta" in event_names
    assert event_names[-1] == "done"


@pytest.mark.asyncio
async def test_google_tasks_pull_preserves_local_reminder_time_and_heals_midnight_z(
    isolated_test_env: Path,
) -> None:
    """Google Tasks date-only T00:00:00.000Z due must not overwrite local reminder/todo time-of-day."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        for k, v in (
            ("google_enabled", "true"),
            ("google_bidirectional_enabled", "true"),
            ("google_sync_tasks", "true"),
            ("google_tasklist_id", "@default"),
        ):
            await db.execute(
                "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES (?, ?, 0)",
                (k, v),
            )

        rem = await create_schedule_item(
            db,
            ScheduleItemCreate(kind="reminder", title="打掃", remind_at="2026-12-30T16:00:00+08:00"),
            emit_event=False,
        )
        todo = await create_schedule_item(
            db,
            ScheduleItemCreate(kind="todo", title="晚間讀書", start_at="2026-12-30T21:00:00+08:00"),
            emit_event=False,
        )
        polluted = await create_schedule_item(
            db,
            ScheduleItemCreate(
                kind="reminder",
                title="跑步",
                start_at="2026-12-30T00:00:00.000Z",
                remind_at="2026-12-30T19:00:00",
            ),
            emit_event=False,
        )
        for local_id, ext_id in ((rem.id, "gt-1"), (todo.id, "gt-2"), (polluted.id, "gt-3")):
            await db.execute(
                """
                INSERT INTO external_sync_links (entity_type, local_item_id, provider, external_id, external_etag, last_synced_at)
                VALUES ('schedule_item', ?, 'google_tasks', ?, 'old-etag', '2026-12-29T00:00:00Z')
                """,
                (local_id, ext_id),
            )
        await db.commit()

        cfg = await get_google_runtime_config(db)
        remote_items = [
            {"id": "gt-1", "etag": "e-1", "title": "打掃", "notes": "", "due": "2026-12-30T00:00:00.000Z", "status": "needsAction"},
            {"id": "gt-2", "etag": "e-2", "title": "晚間讀書", "notes": "", "due": "2026-12-30T00:00:00.000Z", "status": "needsAction"},
            {"id": "gt-3", "etag": "e-3", "title": "跑步", "notes": "", "due": "2026-12-30T00:00:00.000Z", "status": "needsAction"},
            {"id": "gt-new", "etag": "e-4", "title": "新遠端待辦", "notes": "", "due": "2026-12-31T00:00:00.000Z", "status": "needsAction"},
        ]
        with respx.mock(assert_all_called=True) as mock:
            mock.get("https://tasks.googleapis.com/tasks/v1/lists/%40default/tasks").mock(
                return_value=httpx.Response(200, json={"items": remote_items})
            )
            await pull_google_tasks_incremental(db, cfg, token="fake-token")

        rem_after = await get_schedule_item(db, rem.id)
        todo_after = await get_schedule_item(db, todo.id)
        polluted_after = await get_schedule_item(db, polluted.id)
        new_row = await (
            await db.execute("SELECT start_at FROM schedule_items WHERE title = '新遠端待辦'")
        ).fetchone()

        assert rem_after is not None and rem_after.start_at is None
        assert rem_after.remind_at == "2026-12-30T16:00:00+08:00"
        assert todo_after is not None and todo_after.start_at == "2026-12-30T21:00:00+08:00"
        assert polluted_after is not None and polluted_after.start_at is None
        assert polluted_after.remind_at == "2026-12-30T19:00:00"
        assert new_row is not None and str(new_row["start_at"]) == "2026-12-31"


def test_m15e_2_source_line_caps_and_cubic_ast_isolation() -> None:
    """Enforce main.py < 80L, all app/src/tools source files <= 300L, and cubic_gateway AST isolation."""
    main_lines = len((WASAT_ROOT / "backend/app/main.py").read_text(encoding="utf-8").splitlines())
    assert main_lines < 80, f"main.py exceeded 80 lines: {main_lines}"

    for folder in ("backend/app", "frontend/src", "tools"):
        for path in (WASAT_ROOT / folder).rglob("*"):
            if path.suffix in (".py", ".ts", ".tsx", ".css") and path.is_file():
                cnt = len(path.read_text(encoding="utf-8").splitlines())
                assert cnt <= 300, f"{path.relative_to(WASAT_ROOT)} has {cnt} lines (> 300)"

    for py_file in (WASAT_ROOT / "backend/app/cubic_gateway").rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("app."):
                assert node.module.startswith(("app.core", "app.cubic_gateway")), node.module
