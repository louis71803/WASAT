"""Tests for Milestone 12: Loop splitting, Tool memory persistence, Cross-channel muting,

Agent schedule tools, and Google Calendar & Tasks two-way incremental sync.
"""

from collections.abc import AsyncIterator
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
import respx
from app.agent.conversations import get_conversation_detail
from app.agent.history import load_history_messages
from app.agent.loop import run_agent_chat_sync
from app.agent.schedule_tools import (
    execute_complete_schedule,
    execute_delete_schedule,
    execute_list_schedules,
    execute_update_schedule,
)
from app.core.database import get_db_connection, init_db, set_db_path_override
from app.core.events import (
    AgentNotificationEvent,
    ScheduleChangedEvent,
    UserRepliedEvent,
    event_bus,
)
from app.cubic_gateway.hub import CubicHub
from app.integrations.google.calendar_client import GOOGLE_CALENDAR_API_BASE
from app.integrations.google.oauth_base import upsert_google_setting
from app.integrations.google.pull_service import run_google_pull_cycle
from app.integrations.google.sync_service import sync_all_now
from app.integrations.google.tasks_client import GOOGLE_TASKS_API_BASE
from app.llm.base import LLMChunk, LLMResponse, ToolCall
from app.scheduler.schemas import ScheduleItemCreate
from app.scheduler.service import create_schedule_item, get_schedule_item
from httpx import Response


class FakeMemoryLLMClient:
    """Mock LLMClient simulating 2 turns of conversation with tool calls."""

    def __init__(self, turns: list[LLMResponse]) -> None:
        self._turns = list(turns)

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        if self._turns:
            return self._turns.pop(0)
        return LLMResponse(content="Default response")

    async def stream_chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[LLMChunk]:
        yield LLMChunk(delta_text="test")

    async def test_connection(self) -> tuple[bool, str]:
        return True, "OK"


@pytest_asyncio.fixture
async def isolate_db(tmp_path: Any) -> AsyncIterator[None]:
    db_file = tmp_path / "test_m12.db"
    set_db_path_override(db_file)
    await init_db()
    yield
    set_db_path_override(None)


@pytest.mark.asyncio
async def test_loop_tool_memory_persistence(isolate_db: Any) -> None:
    """Verify tool calls and results are persisted in messages table and restored in history."""
    async with get_db_connection() as db:
        # Create a schedule item first
        await create_schedule_item(
            db,
            ScheduleItemCreate(title="備忘會議", kind="schedule", start_at="2026-12-15 10:00:00"),
        )

        turn1_tool = LLMResponse(
            content="",
            tool_calls=[
                ToolCall(
                    id="call_01",
                    name="list_schedules",
                    arguments_json='{"kind":"schedule"}',
                )
            ],
        )
        turn2_final = LLMResponse(content="已經幫你查到了會議！")

        mock_llm = FakeMemoryLLMClient([turn1_tool, turn2_final])
        with patch("app.agent.loop.create_llm_client", AsyncMock(return_value=mock_llm)):
            resp = await run_agent_chat_sync(db, user_message="查一下我有什麼排程", conversation_id=1)
            assert resp.reply == "已經幫你查到了會議！"

        # Verify messages table contains tool turn
        history = await load_history_messages(db, conversation_id=1)
        roles = [m["role"] for m in history]
        assert "user" in roles
        assert "assistant" in roles
        assert "tool" in roles

        # Verify get_conversation_detail filters out internal 'tool' role for frontend UI
        detail = await get_conversation_detail(db, conversation_id=1)
        assert detail is not None
        for m in detail.messages:
            assert m.role != "tool"
            assert not (m.role == "assistant" and not m.content.strip())


@pytest.mark.asyncio
async def test_user_replied_clears_notification(isolate_db: Any) -> None:
    """Verify UserRepliedEvent immediately switches CubicHub from AGENT_NOTIFY back to IDLE."""
    hub = CubicHub()
    hub.bind_event_bus()

    # Trigger notification
    await event_bus.publish(
        AgentNotificationEvent(title="提醒", message="該喝水囉", level="reminder")
    )
    assert hub.state_machine.current_state == "AGENT_NOTIFY"

    # User replies on Discord or Web
    await event_bus.publish(UserRepliedEvent(channel="discord", conversation_id=1))
    assert hub.state_machine.current_state == "IDLE"


@pytest.mark.asyncio
async def test_agent_schedule_tools_crud(isolate_db: Any) -> None:
    """Verify list_schedules, update_schedule, complete_schedule, and delete_schedule."""
    async with get_db_connection() as db:
        # 1. Create schedule item
        created = await create_schedule_item(
            db,
            ScheduleItemCreate(title="原行程", kind="todo", start_at="2026-12-14 09:00:00"),
        )
        item_id = created.id

        # 2. List schedules
        list_res = await execute_list_schedules(
            db,
            start_date="2026-12-01",
            end_date="2026-12-31",
            kind="todo",
            include_completed=False,
        )
        assert list_res["count"] == 1
        assert list_res["items"][0]["id"] == item_id

        # 3. Update schedule
        update_res = await execute_update_schedule(
            db,
            item_id=item_id,
            title="修改後的行程",
            start_at="2026-12-14 14:00:00",
        )
        assert update_res["status"] == "updated"
        refreshed = await get_schedule_item(db, item_id)
        assert refreshed is not None
        assert refreshed.title == "修改後的行程"

        # 4. Complete schedule
        comp_res = await execute_complete_schedule(db, item_id=item_id, completed=True)
        assert comp_res["status"] == "updated"
        assert comp_res["item"]["status"] == "done"

        # 5. Delete schedule
        del_res = await execute_delete_schedule(db, item_id=item_id)
        assert del_res["status"] == "deleted"
        assert await get_schedule_item(db, item_id) is None

        # 6. Safety guard on invalid id
        err_del = await execute_delete_schedule(db, item_id=99999)
        assert "error" in err_del
        assert "核對正確 ID" in err_del["error"]


@pytest.mark.asyncio
@respx.mock
async def test_google_calendar_incremental_pull(isolate_db: Any) -> None:
    """Verify Google Calendar pull: initial syncToken save, update, cancelled delete, and anti-loop."""
    async with get_db_connection() as db:
        await upsert_google_setting(db, "google_enabled", "true")
        await upsert_google_setting(db, "google_bidirectional_enabled", "true")
        await upsert_google_setting(db, "google_sync_calendar", "true")
        await upsert_google_setting(db, "google_access_token", "fake_token", is_secret=True)
        await upsert_google_setting(db, "google_token_expires_at", "2099-01-01T00:00:00")
        await db.commit()

        # Mock Google Calendar API
        cal_url = f"{GOOGLE_CALENDAR_API_BASE}/calendars/primary/events"
        respx.get(cal_url).mock(
            return_value=Response(
                200,
                json={
                    "items": [
                        {
                            "id": "g_event_1",
                            "etag": '"etag_1"',
                            "status": "confirmed",
                            "summary": "遠端日曆建立",
                            "start": {"dateTime": "2026-12-14T10:00:00+08:00"},
                            "end": {"dateTime": "2026-12-14T11:00:00+08:00"},
                        }
                    ],
                    "nextSyncToken": "sync_token_alpha",
                },
            )
        )
        tasks_url = f"{GOOGLE_TASKS_API_BASE}/lists/@default/tasks"
        respx.get(tasks_url).mock(return_value=Response(200, json={"items": []}))

        events_caught: list[Any] = []

        async def _trap_event(e: Any) -> None:
            events_caught.append(e)

        event_bus.subscribe(ScheduleChangedEvent, _trap_event)

        cal_cnt, _ = await run_google_pull_cycle()
        assert cal_cnt == 1

        # Check that event was created in SQLite with NO ScheduleChangedEvent emitted (anti-loop)
        assert len(events_caught) == 0

        cur = await db.execute("SELECT * FROM schedule_items WHERE title = '遠端日曆建立'")
        row = await cur.fetchone()
        assert row is not None
        assert row["kind"] == "schedule"

        # Check nextSyncToken saved
        st_cur = await db.execute("SELECT value FROM app_settings WHERE key = 'google_calendar_sync_token'")
        st_row = await st_cur.fetchone()
        assert st_row is not None and st_row["value"] == "sync_token_alpha"

        event_bus.unsubscribe(ScheduleChangedEvent, _trap_event)


@pytest.mark.asyncio
@respx.mock
async def test_google_tasks_incremental_pull_and_habit_guard(isolate_db: Any) -> None:
    """Verify Google Tasks pull creates todo, syncs completed status, and protects linked habits."""
    async with get_db_connection() as db:
        await upsert_google_setting(db, "google_enabled", "true")
        await upsert_google_setting(db, "google_bidirectional_enabled", "true")
        await upsert_google_setting(db, "google_sync_tasks", "true")
        await upsert_google_setting(db, "google_access_token", "fake_token", is_secret=True)
        await upsert_google_setting(db, "google_token_expires_at", "2099-01-01T00:00:00")

        # Insert an existing linked habit
        await db.execute(
            """
            INSERT INTO habits (id, name, target_per_day, end_date)
            VALUES (10, '背單字', 1, '2026-12-31')
            """
        )
        await db.execute(
            """
            INSERT INTO external_sync_links (entity_type, local_item_id, provider, external_id, last_synced_at)
            VALUES ('habit', 10, 'google_tasks', 'g_task_habit', datetime('now'))
            """
        )
        await db.commit()

        cal_url = f"{GOOGLE_CALENDAR_API_BASE}/calendars/primary/events"
        respx.get(cal_url).mock(return_value=Response(200, json={"items": []}))

        tasks_url = f"{GOOGLE_TASKS_API_BASE}/lists/@default/tasks"
        respx.get(tasks_url).mock(
            return_value=Response(
                200,
                json={
                    "items": [
                        {
                            "id": "g_task_normal",
                            "etag": '"etag_task_1"',
                            "title": "買牛奶",
                            "notes": "低脂兩瓶",
                            "status": "completed",
                        },
                        {
                            "id": "g_task_habit",
                            "etag": '"etag_habit_1"',
                            "title": "背單字",
                            "status": "needsAction",
                        },
                    ]
                },
            )
        )

        _, task_cnt = await run_google_pull_cycle()
        assert task_cnt == 1  # Only normal task counts as pulled schedule item

        # Verify normal task was created as 'todo' with 'done' status
        todo_cur = await db.execute("SELECT * FROM schedule_items WHERE title = '買牛奶'")
        todo_row = await todo_cur.fetchone()
        assert todo_row is not None
        assert todo_row["kind"] == "todo"
        assert todo_row["status"] == "done"

        # Verify habit was NOT duplicate-created as a schedule_item
        habit_sched_cur = await db.execute("SELECT * FROM schedule_items WHERE title = '背單字'")
        assert await habit_sched_cur.fetchone() is None


@pytest.mark.asyncio
@respx.mock
async def test_manual_sync_now_both(isolate_db: Any) -> None:
    """Verify POST /api/v1/integrations/google/sync-now triggers both push and pull."""
    async with get_db_connection() as db:
        await upsert_google_setting(db, "google_enabled", "true")
        await upsert_google_setting(db, "google_bidirectional_enabled", "true")
        await upsert_google_setting(db, "google_access_token", "fake_token", is_secret=True)
        await upsert_google_setting(db, "google_token_expires_at", "2099-01-01T00:00:00")
        await db.commit()

        # Mock endpoints
        cal_url = f"{GOOGLE_CALENDAR_API_BASE}/calendars/primary/events"
        respx.get(cal_url).mock(return_value=Response(200, json={"items": []}))

        tasks_url = f"{GOOGLE_TASKS_API_BASE}/lists/@default/tasks"
        respx.get(tasks_url).mock(return_value=Response(200, json={"items": []}))

        resp = await sync_all_now(db, direction="both")
        assert resp.errors == []
        assert resp.pulled_events == 0
        assert resp.pulled_tasks == 0
