"""Regression tests for Milestone 12.1 hotfixes (BUG-006 ~ BUG-009)."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import respx
from app.agent.history import load_history_messages
from app.agent.persona import build_system_prompt
from app.agent.tools import dispatch_agent_tool
from app.core.database import get_db_connection, init_db
from app.core.events import AgentNotificationEvent, event_bus
from app.integrations.google.calendar_client import GOOGLE_CALENDAR_API_BASE
from app.integrations.google.oauth_base import GoogleRuntimeConfig
from app.integrations.google.pull_service import pull_google_calendar_incremental
from app.scheduler.pomodoro import pomodoro_manager
from app.scheduler.schemas import ScheduleItemCreate
from app.scheduler.service import create_schedule_item, list_schedule_items
from app.scheduler.timeline import get_timeline_view
from httpx import Response


@pytest.mark.asyncio
async def test_bug006_single_day_query_hits_all_kinds_and_formats(isolated_test_env: Path) -> None:
    """BUG-006: single-day query matches 10-char all-day, ISO+tz timestamp, and remind_at-only items."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        await create_schedule_item(
            db,
            ScheduleItemCreate(kind="schedule", title="全天行程", start_at="2026-12-13", end_at="2026-12-14"),
        )
        await create_schedule_item(
            db,
            ScheduleItemCreate(kind="schedule", title="帶時區行程", start_at="2026-12-13T11:00:00+08:00", end_at="2026-12-13T12:30:00+08:00"),
        )
        await create_schedule_item(
            db,
            ScheduleItemCreate(kind="todo", title="當日待辦", start_at="2026-12-13T00:00:00Z"),
        )
        await create_schedule_item(
            db,
            ScheduleItemCreate(kind="reminder", title="僅填提醒時間", start_at=None, remind_at="2026-12-13T20:00:00+08:00"),
        )
        await create_schedule_item(
            db,
            ScheduleItemCreate(kind="schedule", title="隔天行程", start_at="2026-12-14T09:00:00+08:00"),
        )

        items = await list_schedule_items(db, start_date="2026-12-13", end_date="2026-12-13", within_days=None)
        titles = {i.title for i in items}
        assert titles == {"全天行程", "帶時區行程", "當日待辦", "僅填提醒時間"}


@pytest.mark.asyncio
async def test_bug007_no_fake_1439_minutes_for_todo_all_day_or_missing_end(isolated_test_env: Path) -> None:
    """BUG-007: todo, reminder, missing end_at, and all-day events count as 0 minutes (never 1439)."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        todo = await create_schedule_item(
            db,
            ScheduleItemCreate(
                kind="todo",
                title="說理(I) (26頁)",
                category="study",
                start_at="2026-12-13T00:00:00",
                end_at="2026-12-13T23:59:00",
            ),
        )
        assert todo.end_at is None

        await create_schedule_item(
            db,
            ScheduleItemCreate(kind="schedule", title="純日期全天", category="life", start_at="2026-12-13", end_at="2026-12-14"),
        )
        await create_schedule_item(
            db,
            ScheduleItemCreate(kind="schedule", title="無結束時間", category="life", start_at="2026-12-13T14:00:00"),
        )
        await create_schedule_item(
            db,
            ScheduleItemCreate(
                kind="schedule",
                title="真實時段閱讀",
                category="study",
                start_at="2026-12-13T10:00:00+08:00",
                end_at="2026-12-13T11:30:00+08:00",
            ),
        )

        tl = await get_timeline_view(db, view="day", date_str="2026-12-13")
        by_title = {ev.title: ev for ev in tl.events}

        assert by_title["說理(I) (26頁)"].duration_min == 0
        assert by_title["純日期全天"].duration_min == 0
        assert by_title["純日期全天"].is_all_day is True
        assert by_title["無結束時間"].duration_min == 0
        assert by_title["真實時段閱讀"].duration_min == 90

        study_stat = next(s for s in tl.category_stats if s.category == "study")
        assert study_stat.total_minutes == 90


@pytest.mark.asyncio
async def test_bug008_pomodoro_wall_clock_prompt_and_tool(isolated_test_env: Path) -> None:
    """BUG-008A/B: Pomodoro uses UTC wall clock, transitions immediately when expired, and injects into System Prompt."""
    await init_db(isolated_test_env)
    notifications: list[AgentNotificationEvent] = []

    async def _on_notify(ev: AgentNotificationEvent) -> None:
        notifications.append(ev)

    event_bus.subscribe(AgentNotificationEvent, _on_notify)

    async with get_db_connection(isolated_test_env) as db:
        await pomodoro_manager.start("閱讀說理", 1500, db=db)

        running_prompt = await build_system_prompt(db)
        assert 'Pomodoro: Running "閱讀說理"' in running_prompt

        tool_outcome = await dispatch_agent_tool(db, "get_pomodoro_status", {})
        assert tool_outcome.data["status"] == "running"
        assert tool_outcome.data["task_title"] == "閱讀說理"

        # Simulate 26 minutes elapsed on real UTC wall clock (past 25m duration)
        pomodoro_manager.started_at = (datetime.now(UTC) - timedelta(minutes=26)).isoformat()
        expired_status = pomodoro_manager.get_status()
        assert expired_status.status == "completed"
        assert expired_status.remaining_sec == 0
        assert expired_status.progress_pct == 100

        # Calling get_status again must not emit duplicate completion notifications
        pomodoro_manager.get_status()
        if pomodoro_manager._finalize_task is not None:
            await pomodoro_manager._finalize_task
        assert len(notifications) == 1

        # Verify DB status was updated to completed
        cur = await db.execute("SELECT status, elapsed_sec FROM pomodoro_sessions WHERE id = ?", (expired_status.session_id,))
        row = await cur.fetchone()
        assert row is not None
        assert row["status"] == "completed"
        assert int(row["elapsed_sec"]) == 1500

        after_prompt = await build_system_prompt(db)
        assert "Pomodoro: None running" in after_prompt


@pytest.mark.asyncio
async def test_bug008_history_local_timestamp_prefix_without_mutating_db(isolated_test_env: Path) -> None:
    """BUG-008C: load_history_messages prepends user-timezone [MM/DD HH:MM] only for LLM prompt."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret, updated_at) VALUES ('timezone', 'Asia/Taipei', 0, datetime('now'))"
        )
        cur = await db.execute(
            "INSERT INTO conversations (title, channel, is_archived) VALUES ('跨午夜測試', 'web', 0)"
        )
        conv_id = cur.lastrowid or 1
        # 2026-12-13 15:45:00 UTC == 2026-12-13 23:45 Asia/Taipei
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, 'user', '啟動番茄鐘', '2026-12-13 15:45:00')",
            (conv_id,),
        )
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, 'assistant', '好的已啟動', '2026-12-13 15:45:05')",
            (conv_id,),
        )
        await db.commit()

        msgs = await load_history_messages(db, conv_id)
        assert len(msgs) == 2
        assert msgs[0]["content"] == "[12/13 23:45] 啟動番茄鐘"
        # M13A: assistant messages MUST NOT receive [MM/DD HH:MM] prefix to prevent timestamp echoing
        assert msgs[1]["content"] == "好的已啟動"

        # Verify SQLite raw content remains untouched
        raw_cur = await db.execute(
            "SELECT content FROM messages WHERE conversation_id = ? ORDER BY id ASC",
            (conv_id,),
        )
        raw_rows = await raw_cur.fetchall()
        assert [str(r["content"]) for r in raw_rows] == ["啟動番茄鐘", "好的已啟動"]


@pytest.mark.asyncio
@respx.mock
async def test_bug009_google_calendar_pull_marks_past_events_done(isolated_test_env: Path) -> None:
    """BUG-009: Google Calendar pull auto-marks ended events as done while keeping future events pending."""
    await init_db(isolated_test_env)
    cal_url = f"{GOOGLE_CALENDAR_API_BASE}/calendars/primary/events"
    respx.get(cal_url).mock(
        return_value=Response(
            200,
            json={
                "items": [
                    {
                        "id": "past_timed",
                        "etag": '"e1"',
                        "status": "confirmed",
                        "summary": "天文社星趴",
                        "start": {"dateTime": "2020-01-01T10:00:00Z"},
                        "end": {"dateTime": "2020-01-01T12:00:00Z"},
                    },
                    {
                        "id": "past_allday",
                        "etag": '"e2"',
                        "status": "confirmed",
                        "summary": "過去全天事件",
                        "start": {"date": "2020-01-02"},
                        "end": {"date": "2020-01-03"},
                    },
                    {
                        "id": "future_timed",
                        "etag": '"e3"',
                        "status": "confirmed",
                        "summary": "未來會議",
                        "start": {"dateTime": "2030-01-01T10:00:00Z"},
                        "end": {"dateTime": "2030-01-01T11:00:00Z"},
                    },
                ]
            },
        )
    )

    cfg = GoogleRuntimeConfig(
        enabled=True,
        bidirectional_enabled=True,
        pull_interval_minutes=10,
        client_id="cid",
        client_secret="csec",
        access_token="tok",
        refresh_token="rtok",
        token_expires_at="2099-01-01T00:00:00",
        account_email="test@example.com",
        sync_calendar=True,
        sync_tasks=False,
        calendar_id="primary",
        tasklist_id="@default",
        calendar_sync_token="",
        tasks_last_pulled_at="",
        last_error="",
        last_synced_at="",
    )

    async with get_db_connection(isolated_test_env) as db:
        count = await pull_google_calendar_incremental(db, cfg, "fake_token")
        assert count == 3

        cur = await db.execute("SELECT title, status FROM schedule_items")
        status_map = {str(r["title"]): str(r["status"]) for r in await cur.fetchall()}
        assert status_map["天文社星趴"] == "done"
        assert status_map["過去全天事件"] == "done"
        assert status_map["未來會議"] == "pending"
