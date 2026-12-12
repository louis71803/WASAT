"""Tests for Habit Tracker CRUD, user-timezone check-ins, streaks, heatmap, Agent tools, and Cubic events."""

import json
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from app.core.database import get_db_connection, init_db
from app.habits.schemas import HabitCreate, HabitLogCreate
from app.habits.service import (
    compute_heatmap_level,
    compute_streaks,
    create_habit,
    get_user_local_today,
    log_habit_checkin,
)
from app.llm.base import LLMChunk, LLMResponse, ToolCall
from app.llm.factory import set_llm_client_override
from app.main import app
from fastapi.testclient import TestClient


class ScriptedHabitLLM:
    """Deterministic LLM mock for testing Agent list_habits and log_habit tools."""

    def __init__(self, responses: list[LLMResponse]) -> None:
        self.responses = list(responses)

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        if self.responses:
            return self.responses.pop(0)
        return LLMResponse(content="Done.", tool_calls=[], model="mock")

    async def stream_chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[LLMChunk]:
        resp = await self.chat(messages, tools=tools, temperature=temperature)
        yield LLMChunk(delta_text=resp.content, tool_calls=resp.tool_calls, finish_reason="stop")

    async def test_connection(self) -> tuple[bool, str]:
        return True, "Mock OK"


def test_habits_crud_log_undo_and_heatmap(isolated_test_env: Path) -> None:
    """Verify CRUD, check-in logging, undo deletion, and 365-day heatmap levels 0..4."""
    with TestClient(app) as client:
        # 1. Create habit
        create_res = client.post(
            "/api/v1/habits",
            json={
                "name": "重訓健身",
                "icon": "💪",
                "color": "#22c55e",
                "unit": "次",
                "target_per_day": 1,
            },
        )
        assert create_res.status_code == 201
        habit = create_res.json()
        habit_id = habit["id"]
        assert habit["color"] == "#22C55E"
        assert habit["today_count"] == 0

        # Duplicate name returns 409
        dup_res = client.post("/api/v1/habits", json={"name": "重訓健身"})
        assert dup_res.status_code == 409

        # 2. Update habit
        patch_res = client.patch(
            f"/api/v1/habits/{habit_id}",
            json={"target_per_day": 2, "unit": "組"},
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["target_per_day"] == 2
        assert patch_res.json()["unit"] == "組"

        # 3. Log check-ins (first +1 -> level 2, second +1 -> level 3, third +1 -> level 4)
        log1 = client.post(f"/api/v1/habits/{habit_id}/log", json={"count": 1, "note": "暖身"})
        assert log1.status_code == 201
        assert log1.json()["today_total"] == 1
        assert log1.json()["current_streak"] == 1
        log1_id = log1.json()["id"]

        log2 = client.post(f"/api/v1/habits/{habit_id}/log", json={"count": 2})
        assert log2.status_code == 201
        assert log2.json()["today_total"] == 3
        log2_id = log2.json()["id"]

        # Verify list reflects today_count & today_log_ids
        listed = client.get("/api/v1/habits").json()
        assert len(listed) == 1
        assert listed[0]["today_count"] == 3
        assert listed[0]["today_log_ids"] == [log1_id, log2_id]

        # 4. Heatmap shows level 4 for today
        hm = client.get(f"/api/v1/habits/heatmap?days=30&habit_id={habit_id}").json()
        assert len(hm["cells"]) == 30
        assert hm["total_logs"] == 3
        assert hm["active_days"] == 1
        assert hm["cells"][-1]["level"] == 4
        assert hm["cells"][0]["level"] == 0
        assert hm["cells"][-1]["details"][0]["habit_name"] == "重訓健身"

        # 5. Undo second check-in
        undo_res = client.delete(f"/api/v1/habits/logs/{log2_id}")
        assert undo_res.status_code == 204
        after_undo = client.get("/api/v1/habits").json()
        assert after_undo[0]["today_count"] == 1

        # 6. Delete habit cascades logs
        del_res = client.delete(f"/api/v1/habits/{habit_id}")
        assert del_res.status_code == 204
        assert client.get("/api/v1/habits").json() == []


@pytest.mark.asyncio
async def test_timezone_cross_day_and_streak_logic(isolated_test_env: Path) -> None:
    """Verify IANA timezone local date resolution and unbroken/broken streak calculation."""
    await init_db(isolated_test_env)
    # 2026-12-11 18:30 UTC -> Asia/Taipei (UTC+8) is 2026-12-12 02:30; Europe/Dublin (UTC+0) is 2026-12-11
    cross_utc = datetime(2026, 12, 11, 18, 30, 0, tzinfo=UTC)

    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            "INSERT INTO app_settings (key, value, is_secret) VALUES ('timezone', 'Asia/Taipei', 0)"
        )
        await db.commit()
        tw_today = await get_user_local_today(db, now_utc=cross_utc)
        assert tw_today == date(2026, 12, 12)

        habit = await create_habit(db, HabitCreate(name="冥想", icon="🧘"))
        logged = await log_habit_checkin(db, habit.id, HabitLogCreate(count=1), now_utc=cross_utc)
        assert logged is not None
        assert logged.log_date == "2026-12-12"

        await db.execute("UPDATE app_settings SET value = 'Europe/Dublin' WHERE key = 'timezone'")
        await db.commit()
        ie_today = await get_user_local_today(db, now_utc=cross_utc)
        assert ie_today == date(2026, 12, 11)

    # Streak unit checks:
    today = date(2026, 12, 12)
    # Logged yesterday & day before (not yet today) -> current_streak remains alive (2)
    cur_alive, longest_alive = compute_streaks(
        {today - timedelta(days=1), today - timedelta(days=2), today - timedelta(days=10)},
        today,
    )
    assert cur_alive == 2
    assert longest_alive == 2

    # Missed yesterday & today -> current_streak resets to 0, longest remains 3
    cur_broken, longest_kept = compute_streaks(
        {today - timedelta(days=2), today - timedelta(days=3), today - timedelta(days=4)},
        today,
    )
    assert cur_broken == 0
    assert longest_kept == 3

    # Level checks for target=10
    assert compute_heatmap_level(0, 10) == 0
    assert compute_heatmap_level(2, 10) == 1
    assert compute_heatmap_level(5, 10) == 2
    assert compute_heatmap_level(10, 10) == 3
    assert compute_heatmap_level(15, 10) == 4


def test_agent_habit_tools_fuzzy_match_and_unknown_guard(isolated_test_env: Path) -> None:
    """Verify Agent log_habit matches case-insensitively/substring and rejects unknown habits cleanly."""
    with TestClient(app) as client:
        client.post("/api/v1/habits", json={"name": "Daily Workout", "icon": "💪", "unit": "分鐘", "target_per_day": 30})

        # 1. Fuzzy match ("workout") succeeds
        llm_match = ScriptedHabitLLM(
            [
                LLMResponse(
                    tool_calls=[
                        ToolCall(
                            id="h1",
                            name="log_habit",
                            arguments_json=json.dumps({"habit_name": "workout", "count": 40, "note": "腿部訓練"}),
                        )
                    ]
                ),
                LLMResponse(content="已為您打卡 Daily Workout 40 分鐘！"),
            ]
        )
        set_llm_client_override(llm_match)
        res_ok = client.post("/api/v1/agent/chat", json={"message": "我剛做完 workout 40 分鐘", "stream": False})
        assert res_ok.status_code == 200
        body_ok = res_ok.json()
        assert body_ok["tool_cards"][0]["result"]["status"] == "logged"
        assert body_ok["tool_cards"][0]["result"]["log"]["today_total"] == 40

        # 2. Unknown habit ("彈吉他") returns available_habits without creating duplicate
        llm_unknown = ScriptedHabitLLM(
            [
                LLMResponse(
                    tool_calls=[
                        ToolCall(
                            id="h2",
                            name="log_habit",
                            arguments_json=json.dumps({"habit_name": "彈吉他", "count": 1}),
                        )
                    ]
                ),
                LLMResponse(content="找不到「彈吉他」習慣，目前僅有 Daily Workout。"),
            ]
        )
        set_llm_client_override(llm_unknown)
        res_miss = client.post("/api/v1/agent/chat", json={"message": "幫我打卡彈吉他", "stream": False})
        assert res_miss.status_code == 200
        miss_result = res_miss.json()["tool_cards"][0]["result"]
        assert miss_result["status"] == "not_found"
        assert any("Daily Workout" in item for item in miss_result["available_habits"])
        assert len(client.get("/api/v1/habits").json()) == 1


def test_habit_logged_event_pushes_cubic_notify(isolated_test_env: Path) -> None:
    """Verify logging a habit publishes HabitLoggedEvent and pushes AGENT_NOTIFY to /ws/cubic."""
    with TestClient(app) as client:
        habit = client.post("/api/v1/habits", json={"name": "健身", "target_per_day": 1}).json()
        with client.websocket_connect("/ws/cubic") as ws:
            _ = ws.receive_json()  # initial snapshot
            log_res = client.post(f"/api/v1/habits/{habit['id']}/log", json={"count": 1})
            assert log_res.status_code == 201

            frame = ws.receive_json()
            assert frame["type"] == "state_update"
            assert frame["state"] == "AGENT_NOTIFY"
            assert frame["ttl_sec"] == 8
            payload = frame["payload"]
            assert payload["level"] == "info"
            assert payload["avatar_mood"] == "happy"
            assert payload["title"] == "習慣打卡成功"
            assert "健身今日 1/1" in payload["message"]
            assert "已連續 1 天" in payload["message"]
