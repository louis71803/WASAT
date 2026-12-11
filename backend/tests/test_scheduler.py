"""Tests for scheduler CRUD, expiration window protection, Pomodoro manager, and timeline aggregation."""

import asyncio
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from app.core.database import get_db_connection, init_db
from app.core.events import PomodoroUpdatedEvent, ReminderTriggeredEvent, event_bus
from app.main import app
from app.scheduler.engine import check_and_fire_reminders
from app.scheduler.pomodoro import pomodoro_manager
from fastapi.testclient import TestClient


def test_schedule_items_crud(isolated_test_env: Path) -> None:
    """Verify schedule/todo/reminder CRUD endpoints."""
    with TestClient(app) as client:
        # Create
        create_resp = client.post(
            "/api/v1/scheduler/items",
            json={
                "kind": "todo",
                "title": "撰寫 Milestone 3 測試",
                "description": "涵蓋 scheduler 與 cubic",
                "category": "dev",
                "remind_at": "2026-12-11T12:00:00Z",
                "max_delay_hours": 2,
            },
        )
        assert create_resp.status_code == 201
        created = create_resp.json()
        item_id = created["id"]
        assert created["title"] == "撰寫 Milestone 3 測試"
        assert created["status"] == "pending"

        # List
        list_resp = client.get("/api/v1/scheduler/items?kind=todo")
        assert list_resp.status_code == 200
        assert len(list_resp.json()) == 1

        # Patch
        patch_resp = client.patch(
            f"/api/v1/scheduler/items/{item_id}",
            json={"status": "done"},
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["status"] == "done"

        # Delete
        del_resp = client.delete(f"/api/v1/scheduler/items/{item_id}")
        assert del_resp.status_code == 204

        # Read after delete
        get_resp = client.get(f"/api/v1/scheduler/items/{item_id}")
        assert get_resp.status_code == 404


@pytest.mark.asyncio
async def test_scheduler_expiration_and_trigger_protection(isolated_test_env: Path) -> None:
    """Verify max_delay_hours prevents expired reminders while triggering valid due ones."""
    await init_db(isolated_test_env)

    fired_reminders: list[ReminderTriggeredEvent] = []

    async def on_reminder(event: ReminderTriggeredEvent) -> None:
        fired_reminders.append(event)

    event_bus.subscribe(ReminderTriggeredEvent, on_reminder)

    now = datetime.now(UTC)
    due_valid = (now - timedelta(minutes=15)).strftime("%Y-%m-%dT%H:%M:%SZ")
    due_expired = (now - timedelta(hours=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
    future_item = (now + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")

    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            """
            INSERT INTO schedule_items (id, kind, title, category, status, remind_at, max_delay_hours)
            VALUES (1, 'reminder', '準時觸發任務', 'work', 'pending', ?, 2),
                   (2, 'reminder', '過期很久任務', 'work', 'pending', ?, 2),
                   (3, 'reminder', '未來才到期任務', 'work', 'pending', ?, 2)
            """,
            (due_valid, due_expired, future_item),
        )
        await db.commit()

        fired = await check_and_fire_reminders(db)
        assert fired == [1]

        # Check item 1 marked as notified
        cur1 = await db.execute("SELECT notified_at FROM schedule_items WHERE id = 1")
        row1 = await cur1.fetchone()
        assert row1 and row1["notified_at"] is not None

        # Check item 2 cancelled due to exceeding max_delay_hours
        cur2 = await db.execute("SELECT status FROM schedule_items WHERE id = 2")
        row2 = await cur2.fetchone()
        assert row2 and row2["status"] == "cancelled"

    assert len(fired_reminders) == 1
    assert fired_reminders[0].item_id == 1
    assert fired_reminders[0].title == "準時觸發任務"


def test_pomodoro_endpoints_and_timeline_aggregation(isolated_test_env: Path) -> None:
    """Verify Pomodoro timer control and day/week/month timeline statistics."""
    with TestClient(app) as client:
        # 1. Start Pomodoro
        start_resp = client.post(
            "/api/v1/scheduler/pomodoro/start",
            json={"task_title": "開發 Cubic 閘道", "duration_sec": 300},
        )
        assert start_resp.status_code == 200
        pomo = start_resp.json()
        assert pomo["status"] == "running"
        assert pomo["task_title"] == "開發 Cubic 閘道"

        # 2. Pause and Resume
        pause_resp = client.post("/api/v1/scheduler/pomodoro/pause")
        assert pause_resp.status_code == 200
        assert pause_resp.json()["status"] == "paused"

        resume_resp = client.post("/api/v1/scheduler/pomodoro/resume")
        assert resume_resp.status_code == 200
        assert resume_resp.json()["status"] == "running"

        # 3. Stop
        stop_resp = client.post("/api/v1/scheduler/pomodoro/stop")
        assert stop_resp.status_code == 200
        assert stop_resp.json()["status"] == "aborted"

        # 4. Insert an event and test timeline
        today_str = date.today().isoformat()
        client.post(
            "/api/v1/scheduler/items",
            json={
                "kind": "schedule",
                "title": "晨會會議",
                "category": "work",
                "start_at": f"{today_str}T09:00:00",
                "end_at": f"{today_str}T10:00:00",
                "status": "done",
            },
        )

        timeline_resp = client.get(f"/api/v1/timeline?view=day&date={today_str}")
        assert timeline_resp.status_code == 200
        timeline = timeline_resp.json()
        assert timeline["view"] == "day"
        assert timeline["total_events"] >= 1
        assert timeline["completed_events"] >= 1
        assert any(c["category"] == "work" for c in timeline["category_stats"])


def test_scheduler_30_days_upcoming_filter(isolated_test_env: Path) -> None:
    """Verify list_schedule_items filters out items further than 30 days while keeping closer ones."""
    now = datetime.now()
    soon_iso = (now + timedelta(days=5)).strftime("%Y-%m-%dT10:00:00")
    far_iso = (now + timedelta(days=60)).strftime("%Y-%m-%dT10:00:00")

    with TestClient(app) as client:
        client.post(
            "/api/v1/scheduler/items",
            json={"title": "下週行程", "start_at": soon_iso, "category": "work"},
        )
        client.post(
            "/api/v1/scheduler/items",
            json={"title": "兩個月後行程", "start_at": far_iso, "category": "work"},
        )

        # Default within_days=30
        res_30 = client.get("/api/v1/scheduler/items").json()
        titles_30 = [item["title"] for item in res_30]
        assert "下週行程" in titles_30
        assert "兩個月後行程" not in titles_30

        # Override within_days=90
        res_90 = client.get("/api/v1/scheduler/items?within_days=90").json()
        titles_90 = [item["title"] for item in res_90]
        assert "下週行程" in titles_90
        assert "兩個月後行程" in titles_90



@pytest.mark.asyncio
async def test_pomodoro_1s_background_tick_and_completion(isolated_test_env: Path) -> None:
    """Verify Pomodoro background asyncio task ticks every second and completes cleanly."""
    await init_db(isolated_test_env)
    ticks: list[PomodoroUpdatedEvent] = []

    async def on_tick(event: PomodoroUpdatedEvent) -> None:
        ticks.append(event)

    event_bus.subscribe(PomodoroUpdatedEvent, on_tick)
    await pomodoro_manager.start("Quick 1s Test", duration_sec=1)
    await asyncio.sleep(1.3)

    assert len(ticks) >= 2
    assert ticks[0].status == "running"
    assert ticks[-1].status == "completed"
    assert ticks[-1].remaining_sec == 0
