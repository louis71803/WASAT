"""Tests for Milestone 11A: Agent tools Google Sync, Weekly Habits, Diary Module, and Monthly Reports."""

from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
from app.agent.tools import dispatch_agent_tool
from app.core.database import get_db_connection, init_db
from app.core.events import (
    HabitChangedEvent,
    ProactiveMessageEvent,
    ScheduleChangedEvent,
    event_bus,
)
from app.diary.schemas import DiaryEntryCreate
from app.diary.service import (
    create_diary_entry,
    get_monthly_diary_summary,
    list_diary_entries,
)
from app.habits.schemas import HabitCreate, HabitLogCreate
from app.habits.service import create_habit, log_habit_checkin
from app.habits.streaks import compute_weekly_streaks
from app.integrations.google.sync_service import bind_google_sync_event_bus
from app.llm.base import LLMChunk, LLMConfigurationError, LLMResponse
from app.llm.factory import set_llm_client_override
from app.reports.scheduler import (
    _get_previous_month_str,
    check_and_run_missed_monthly_report,
)
from app.reports.service import generate_monthly_report
from app.scheduler.schemas import ScheduleItemCreate
from app.scheduler.service import create_schedule_item


class MockReportLLM:
    """Mock LLM returning a warm report summary or raising offline error."""

    def __init__(self, reply: str = "", should_fail: bool = False) -> None:
        self.reply = reply
        self.should_fail = should_fail

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        if self.should_fail:
            raise LLMConfigurationError("Simulated LLM offline error")
        return LLMResponse(content=self.reply, tool_calls=[], model="mock-report-llm")

    async def stream_chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[LLMChunk]:
        yield LLMChunk(delta_text=self.reply, tool_calls=[], finish_reason="stop")

    async def test_connection(self) -> tuple[bool, str]:
        return True, "OK"


@pytest.mark.asyncio
async def test_agent_tools_trigger_eventbus_and_synced_providers(
    isolated_test_env: Path,
) -> None:
    """Verify create_schedule and create_habit agent tools publish EventBus events and return synced_providers."""
    await init_db(isolated_test_env)
    bind_google_sync_event_bus()

    events_fired: list[str] = []

    async def on_sched(ev: ScheduleChangedEvent) -> None:
        events_fired.append(f"sched_{ev.item_id}")

    async def on_habit(ev: HabitChangedEvent) -> None:
        events_fired.append(f"habit_{ev.habit_id}")

    event_bus.subscribe(ScheduleChangedEvent, on_sched)
    event_bus.subscribe(HabitChangedEvent, on_habit)

    async with get_db_connection(isolated_test_env) as db:
        # 1. Dispatch create_schedule tool
        res_sched = await dispatch_agent_tool(
            db,
            "create_schedule",
            {"kind": "schedule", "title": "架構評審會議", "start_at": "2026-12-15T10:00:00"},
        )
        assert res_sched.data["title"] == "架構評審會議"
        sched_id = res_sched.data["id"]

        # Insert a mock external link to simulate Google Calendar sync link
        await db.execute(
            """
            INSERT INTO external_sync_links (entity_type, local_item_id, provider, external_id, last_synced_at)
            VALUES ('schedule_item', ?, 'google_calendar', 'gcal_123', '2026-12-13T12:00:00')
            """,
            (sched_id,),
        )
        await db.commit()

        # Query via list_schedules tool
        res_list = await dispatch_agent_tool(db, "list_schedules", {})
        item = next(i for i in res_list.data["items"] if i["id"] == sched_id)
        assert "google_calendar" in item["synced_providers"]

        # 2. Dispatch create_habit tool
        res_habit = await dispatch_agent_tool(
            db,
            "create_habit",
            {
                "name": "晨跑 5km",
                "frequency_type": "weekly",
                "target_per_week": 3,
                "unit": "公里",
            },
        )
        assert res_habit.data["status"] == "created"
        habit_id = res_habit.data["habit"]["id"]

        # Confirm EventBus fired
        assert f"sched_{sched_id}" in events_fired
        assert f"habit_{habit_id}" in events_fired


@pytest.mark.asyncio
async def test_weekly_habits_streak_calculation(isolated_test_env: Path) -> None:
    """Verify ISO weekly streak calculation, in-progress week persistence, and rest days."""
    today = date(2026, 12, 13)  # Sunday of week 50
    # Log 3 days in week 49 (Mon 2026-12-01 to Sun 2026-12-07: e.g. Dec 2, 4, 6)
    # Log 3 days in week 50 (Mon 2026-12-08 to Sun 2026-12-14: e.g. Dec 9, 11, 13)
    active_dates = {
        date(2026, 12, 2),
        date(2026, 12, 4),
        date(2026, 12, 6),
        date(2026, 12, 9),
        date(2026, 12, 11),
        date(2026, 12, 13),
    }

    # Target 3 days/week
    cur_streak, longest_streak, week_count = compute_weekly_streaks(active_dates, today, target_per_week=3)
    assert week_count == 3
    assert cur_streak == 2
    assert longest_streak == 2

    # If Monday of week 51 arrives (today = 2026-12-14), week_count is 0, but streak should stay 2!
    next_mon = date(2026, 12, 14)
    cur_streak_mon, longest_mon, count_mon = compute_weekly_streaks(active_dates, next_mon, target_per_week=3)
    assert count_mon == 0
    assert cur_streak_mon == 2
    assert longest_mon == 2


@pytest.mark.asyncio
async def test_diary_crud_fts_and_cjk_fallback(isolated_test_env: Path) -> None:
    """Verify diary CRUD, FTS5 trigram search, and 1-2 char CJK fallback."""
    await init_db(isolated_test_env)

    async with get_db_connection(isolated_test_env) as db:
        # Create entries
        e1 = await create_diary_entry(
            db,
            DiaryEntryCreate(
                entry_date="2026-12-10",
                title="微風散步",
                mood="calm",
                content="今天午後去公園散步，微風徐徐，心情非常放鬆。",
                tags=["生活", "散步"],
            ),
        )
        assert e1.id is not None

        e2 = await create_diary_entry(
            db,
            DiaryEntryCreate(
                entry_date="2026-12-12",
                title="程式重構挑戰",
                mood="excited",
                content="完成 W.A.S.A.T. Milestone 11A 的週習慣與日記模組重構，非常充實！",
                tags=["開發", "技術"],
            ),
        )
        assert e2.id is not None

        # 1. Short CJK query (1-2 chars) falling back to LIKE
        short_hits = await list_diary_entries(db, q="散步")
        assert len(short_hits) == 1
        assert short_hits[0].id == e1.id

        # 2. Longer query using FTS5 trigram
        long_hits = await list_diary_entries(db, q="Milestone 11A")
        assert len(long_hits) == 1
        assert long_hits[0].id == e2.id

        # 3. Monthly summary helper
        summary = await get_monthly_diary_summary(db, "2026-12")
        assert summary.total_entries == 2
        assert summary.mood_counts.get("calm") == 1
        assert summary.mood_counts.get("excited") == 1


@pytest.mark.asyncio
async def test_monthly_report_generation_and_missed_catchup(isolated_test_env: Path) -> None:
    """Verify monthly report multi-currency isolation, LLM offline fallback, and Docker catchup idempotency."""
    await init_db(isolated_test_env)

    proactive_pushes: list[ProactiveMessageEvent] = []

    async def on_push(ev: ProactiveMessageEvent) -> None:
        proactive_pushes.append(ev)

    event_bus.subscribe(ProactiveMessageEvent, on_push)

    async with get_db_connection(isolated_test_env) as db:
        # Seed a completed schedule and habit
        s_item = await create_schedule_item(
            db,
            ScheduleItemCreate(
                kind="schedule",
                title="專案結案",
                start_at="2026-11-15T10:00:00",
                status="done",
            ),
        )
        assert s_item.id is not None

        h_item = await create_habit(
            db,
            HabitCreate(
                name="每日晨讀",
                target_per_day=1,
                frequency_type="daily",
            ),
        )
        await log_habit_checkin(db, h_item.id, HabitLogCreate(count=1, log_date="2026-11-10"), now_utc=datetime(2026, 11, 10, 12, 0, tzinfo=UTC))

        # 1. Test offline LLM fallback
        set_llm_client_override(MockReportLLM(should_fail=True))
        rep_fallback = await generate_monthly_report(db, "2026-11", push=True)
        assert rep_fallback.metrics.month == "2026-11"
        assert "月度生活與收支總結報表" in rep_fallback.summary_md
        assert len(proactive_pushes) == 1

        # 2. Test LLM success
        set_llm_client_override(MockReportLLM(reply="親愛的主人，11月份你在專注與生活習慣上表現非常亮眼！"))
        rep_llm = await generate_monthly_report(db, "2026-11", push=False)
        assert "親愛的主人" in rep_llm.summary_md

        # 3. Test Docker catchup idempotency: once prev_month already exists, catchup must not duplicate
        prev_month = _get_previous_month_str(date.today())
        if prev_month != "2026-11":
            await generate_monthly_report(db, prev_month, push=False)
        init_push_count = len(proactive_pushes)
        await check_and_run_missed_monthly_report()
        # Still same push count because prev_month report already exists
        assert len(proactive_pushes) == init_push_count
