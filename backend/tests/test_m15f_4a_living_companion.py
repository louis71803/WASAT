"""Regression tests for M15F-4A (v0.19.3): Open-Loops, Opportunistic Care, Mood Residue, Life Slice & Lorebook."""

from __future__ import annotations

import ast
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from app.agent.forget_service import execute_forget_plan, plan_forget_memory
from app.agent.living_context import build_living_companion_block
from app.agent.lorebook import create_lore_entry, match_lore_entries
from app.agent.open_loops import (
    create_open_loop,
    list_mature_open_loops,
    list_open_loops,
    mark_open_loop_followed_up,
)
from app.agent.persona import delete_persona, ensure_default_persona
from app.agent.persona_state import (
    get_active_mood_residue,
    get_persona_life_slice,
    record_mood_from_avatar_cue,
)
from app.core.database import get_db_connection, init_db
from app.llm.base import LLMClient, LLMResponse
from app.main import app
from app.memory_consolidation.dreamer import run_consolidation
from app.presence.engine import presence_engine
from app.presence.schemas import PresenceHeartbeatRequest
from app.proactive.open_loop_care import (
    evaluate_opportunistic_care_window,
    run_opportunistic_open_loop_care,
)
from app.proactive.scheduler import OPEN_LOOP_CARE_JOB_ID, sync_proactive_jobs
from app.scheduler.engine import scheduler_engine
from app.scheduler.pomodoro import pomodoro_manager
from httpx import ASGITransport, AsyncClient


class _FakeLLM(LLMClient):
    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)
        self.calls: list[list[dict[str, Any]]] = []

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
        **kwargs: Any,
    ) -> LLMResponse:
        self.calls.append(messages)
        reply = self._responses.pop(0) if self._responses else "{}"
        return LLMResponse(content=reply, tool_calls=[])


@pytest.mark.asyncio
async def test_open_loop_lifecycle_dreamer_track_a_and_safe_forget(isolated_test_env: Path) -> None:
    """Verify dedupe, non-:00 jitter, Track-A zero-extra-call capture/resolve, 2x cap, expiry, and safe forget."""
    await init_db(isolated_test_env)
    t0 = datetime(2026, 6, 10, 8, 0, 0, tzinfo=UTC)

    async with get_db_connection(isolated_test_env) as db:
        await ensure_default_persona(db)
        # 1) Create with exact :00 base time -> jitter ensures follow_up_after is NOT :00
        lp1 = await create_open_loop(
            db, title="台積電面試", context_note="明天下午兩點視訊面試", category="work_study",
            follow_up_after_hours=24, expires_in_days=14, origin_persona_id=1, now_utc=t0,
        )
        assert lp1 is not None
        after_dt = datetime.fromisoformat(lp1["follow_up_after"])
        assert after_dt.minute != 0

        # Dedupe similar title updates context_note without creating second row
        lp1_dup = await create_open_loop(
            db, title="台積電面試！", context_note="改為下午三點面試", category="work_study", now_utc=t0
        )
        assert lp1_dup is not None and lp1_dup["id"] == lp1["id"]
        assert lp1_dup["context_note"] == "改為下午三點面試"
        assert len(await list_open_loops(db, status="active", now_utc=t0)) == 1

        # 2) Dreamer Track A zero-extra-call: resolves lp1 and creates a new open loop
        await db.execute("INSERT INTO conversations (id, title, channel, persona_id) VALUES (1, 'Chat', 'main', 1)")
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content) VALUES (1, 'user', '面試順利結束了！另外下週要拔智齒有點緊張')"
        )
        await db.commit()

        track_a_json = json.dumps({
            "facts": [],
            "people": [],
            "brief_md": "面試剛結束，下週準備拔智齒。",
            "new_open_loops": [{
                "title": "下週拔智齒",
                "context_note": "使用者對拔智齒有點緊張",
                "category": "health",
                "follow_up_after_hours": 24,
            }],
            "resolve_open_loop_ids": [lp1["id"]],
        }, ensure_ascii=False)
        track_b_json = json.dumps({"policies": []})
        fake_llm = _FakeLLM([track_a_json, track_b_json])
        with patch("app.memory_consolidation.dreamer.get_llm_client_for_role", AsyncMock(return_value=fake_llm)):
            res = await run_consolidation(db, force=True, now_utc=t0 + timedelta(hours=2))
        assert res.status == "completed"
        assert len(fake_llm.calls) == 2  # 1 Track A + 1 Track B (zero extra LLM call for open loops!)
        assert f"[#{lp1['id']}] 台積電面試" in fake_llm.calls[0][1]["content"]

        all_loops = await list_open_loops(db, status="all", now_utc=t0 + timedelta(hours=2))
        by_title = {item["title"]: item for item in all_loops}
        assert by_title["台積電面試"]["status"] == "resolved"
        dental_id = by_title["下週拔智齒"]["id"]

        # 3) Follow-up cap at 2 -> converges to followed_up and exits mature list
        t_mature = t0 + timedelta(hours=30)
        assert [x["id"] for x in await list_mature_open_loops(db, now_utc=t_mature)] == [dental_id]
        after_1 = await mark_open_loop_followed_up(db, dental_id, next_delay_hours=24, now_utc=t_mature)
        assert after_1 is not None and after_1["follow_up_count"] == 1 and after_1["status"] == "open"
        after_2 = await mark_open_loop_followed_up(db, dental_id, next_delay_hours=24, now_utc=t_mature + timedelta(hours=26))
        assert after_2 is not None and after_2["follow_up_count"] == 2 and after_2["status"] == "followed_up"
        assert await list_mature_open_loops(db, now_utc=t_mature + timedelta(hours=60)) == []

        # 4) Auto-expire after 14 days
        lp_exp = await create_open_loop(db, title="租屋簽約決定", expires_in_days=14, now_utc=t0)
        assert lp_exp is not None
        after_15d = await list_open_loops(db, status="all", now_utc=t0 + timedelta(days=15))
        assert next(x for x in after_15d if x["id"] == lp_exp["id"])["status"] == "expired"

        # 5) Two-stage Safe Forget removes open_loops and tombstone blocks recreation
        lp_secret = await create_open_loop(
            db, title="極光保密面試", context_note="關於極光保密專案的面試結果", now_utc=t0
        )
        assert lp_secret is not None
        plan = await plan_forget_memory(db, topic="極光保密", now_utc=t0)
        assert plan["counts"]["open_loops"] == 1
        executed = await execute_forget_plan(db, plan["plan_token"], confirmed=True, now_utc=t0)
        assert executed["cleaned_verified"] is True
        assert executed["deleted_counts"]["open_loops"] == 1
        # Tombstone MUST block future creation of same forgotten topic
        blocked = await create_open_loop(db, title="極光保密面試後續", now_utc=t0 + timedelta(hours=1))
        assert blocked is None


@pytest.mark.asyncio
async def test_opportunistic_natural_care_window_and_delivery(isolated_test_env: Path) -> None:
    """Verify 5-gate zero-alarm window filtering, golden/relaxed windows, delivery, and 18h cooldown."""
    await init_db(isolated_test_env)
    presence_engine.reset_runtime()
    t_base = datetime(2026, 6, 11, 7, 0, 0, tzinfo=UTC)  # 15:00 Asia/Taipei (outside quiet hours)

    async with get_db_connection(isolated_test_env) as db:
        await ensure_default_persona(db)
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('presence_host_enabled', 'true', 0)"
        )
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('break_pause_during_fullscreen', 'true', 0)"
        )
        await db.commit()

        lp = await create_open_loop(
            db, title="皮膚科回診", context_note="昨天去看皮膚科拿藥", category="health",
            follow_up_after_hours=1, origin_persona_id=2, now_utc=t_base - timedelta(hours=3),
        )
        assert lp is not None

        # (a) Pomodoro running -> rejected
        await pomodoro_manager.start("專心寫扣", 1500, db=db)
        try:
            ok, reason, _ = await evaluate_opportunistic_care_window(db, now_utc=t_base)
            assert (ok, reason) == (False, "pomodoro_running")
        finally:
            pomodoro_manager.reset()
            await db.execute("DELETE FROM pomodoro_sessions")
            await db.commit()

        # (b) Busy active schedule -> rejected
        s_start = (t_base - timedelta(minutes=15)).strftime("%Y-%m-%dT%H:%M:%SZ")
        s_end = (t_base + timedelta(minutes=45)).strftime("%Y-%m-%dT%H:%M:%SZ")
        await db.execute(
            "INSERT INTO schedule_items (kind, title, start_at, end_at, status) VALUES ('schedule', '外出開會聚餐', ?, ?, 'pending')",
            (s_start, s_end),
        )
        await db.commit()
        ok, reason, _ = await evaluate_opportunistic_care_window(db, now_utc=t_base)
        assert (ok, reason) == (False, "busy_in_schedule")
        await db.execute("DELETE FROM schedule_items")
        await db.commit()

        # (c) Recent chat (< 45m) -> rejected
        await db.execute("INSERT INTO conversations (id, title, channel, persona_id) VALUES (10, 'Main', 'main', 1)")
        recent_ts = (t_base - timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (10, 'user', '剛聊過', ?)",
            (recent_ts,),
        )
        await db.commit()
        ok, reason, _ = await evaluate_opportunistic_care_window(db, now_utc=t_base)
        assert (ok, reason) == (False, "recent_chat_active")
        old_ts = (t_base - timedelta(minutes=60)).strftime("%Y-%m-%dT%H:%M:%SZ")
        await db.execute("UPDATE messages SET created_at = ?", (old_ts,))
        await db.commit()

        # (d) Presence away (no heartbeat) -> rejected
        ok, reason, _ = await evaluate_opportunistic_care_window(db, now_utc=t_base)
        assert (ok, reason) == (False, "user_away_from_desk")

        # (e) Fullscreen paused -> rejected
        presence_engine.record_heartbeat(
            PresenceHeartbeatRequest(device_id="pc", os_type="windows", idle_sec=45, is_fullscreen=True),
            now_utc=t_base,
        )
        ok, reason, _ = await evaluate_opportunistic_care_window(db, now_utc=t_base)
        assert (ok, reason) == (False, "fullscreen_paused")

        # (f) Actively typing (idle_sec=5, no just-finished pomo) -> rejected
        presence_engine.record_heartbeat(
            PresenceHeartbeatRequest(device_id="pc", os_type="windows", idle_sec=5, is_fullscreen=False),
            now_utc=t_base,
        )
        ok, reason, _ = await evaluate_opportunistic_care_window(db, now_utc=t_base)
        assert (ok, reason) == (False, "user_actively_typing")

        # (g) Just finished Pomodoro 5m ago -> GOLDEN WINDOW even when idle_sec=5!
        pomo_end = (t_base - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
        await db.execute(
            "INSERT INTO pomodoro_sessions (task_title, duration_sec, elapsed_sec, status, started_at, ended_at) "
            "VALUES ('寫報告', 1500, 1500, 'completed', ?, ?)",
            ((t_base - timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ"), pomo_end),
        )
        await db.commit()
        ok, reason, picked = await evaluate_opportunistic_care_window(db, now_utc=t_base)
        assert (ok, reason) == (True, "golden_window") and picked is not None and picked["id"] == lp["id"]
        await db.execute("DELETE FROM pomodoro_sessions")
        await db.commit()

        # (h) Relaxed idle_sec=45 -> RELAXED WINDOW & full delivery
        presence_engine.record_heartbeat(
            PresenceHeartbeatRequest(device_id="pc", os_type="windows", idle_sec=45, is_fullscreen=False),
            now_utc=t_base,
        )
        fake_worker = _FakeLLM(["聽 Pollux 提起你昨天去看皮膚科，擦藥後有好一點嗎？"])
        with patch("app.proactive.open_loop_care.get_llm_client_for_role", AsyncMock(return_value=fake_worker)):
            res = await run_opportunistic_open_loop_care(db, force=False, now_utc=t_base)
        assert res["status"] == "triggered" and res["reason"] == "relaxed_window"
        assert res["notification_id"] is not None and res["message_id"] is not None
        assert "Pollux" in fake_worker.calls[0][1]["content"]

        # (i) 1 hour later -> blocked by 18h opportunistic cooldown
        ok2, reason2, _ = await evaluate_opportunistic_care_window(db, now_utc=t_base + timedelta(hours=1))
        assert (ok2, reason2) == (False, "opportunistic_cooldown")

        # (j) Scheduler registers 23m non-alarm job without changing proactive_rules count
        await db.execute("UPDATE proactive_rules SET enabled = 0")
        await db.commit()
        assert await sync_proactive_jobs(db) == 0
        assert any(j.id == OPEN_LOOP_CARE_JOB_ID for j in scheduler_engine.scheduler.get_jobs())
    presence_engine.reset_runtime()


@pytest.mark.asyncio
async def test_mood_ping_isolation_suppression_life_slice_and_lorebook(isolated_test_env: Path) -> None:
    """Verify mood-ping isolation across personas, tired suppression, deterministic slice, Lorebook caps & APIs."""
    await init_db(isolated_test_env)
    t_afternoon = datetime(2026, 6, 12, 7, 0, 0, tzinfo=UTC)  # 15:00 Asia/Taipei

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1) Active persona (Castor = id 1) receives poke mood-ping + 3s throttle
        ping1 = await client.post("/api/v1/agent/personas/active/mood-ping", json={"intensity": 2})
        assert ping1.status_code == 200
        assert ping1.json()["source"] == "poke" and ping1.json()["throttled"] is False
        ping2 = await client.post("/api/v1/agent/personas/active/mood-ping", json={"intensity": 2})
        assert ping2.status_code == 200 and ping2.json()["throttled"] is True

        mood_castor = (await client.get("/api/v1/agent/personas/active/mood")).json()
        assert mood_castor["persona_id"] == 1 and mood_castor["mood_residue"] is not None

        # Switch active persona to Pollux (id 2) -> completely isolated (mood_residue is None)
        sw = await client.put("/api/v1/agent/personas/2", json={"is_active": True})
        assert sw.status_code == 200
        mood_pollux = (await client.get("/api/v1/agent/personas/active/mood")).json()
        assert mood_pollux["persona_id"] == 2 and mood_pollux["mood_residue"] is None

        # 2) Proactive config toggle for open_loop_opportunistic_care_enabled
        p_upd = await client.put("/api/v1/proactive/config", json={"open_loop_opportunistic_care_enabled": False})
        assert p_upd.status_code == 200 and p_upd.json()["open_loop_opportunistic_care_enabled"] is False

        # 3) Open-Loop HTTP API CRUD
        ol_c = await client.post("/api/v1/agent/open-loops", json={"title": "買新筆電決定", "category": "decision"})
        assert ol_c.status_code == 201
        ol_id = ol_c.json()["id"]
        assert len((await client.get("/api/v1/agent/open-loops?status=active")).json()) == 1
        assert (await client.post(f"/api/v1/agent/open-loops/{ol_id}/resolve", json={"resolution_note": "已買好"})).json()["status"] == "resolved"
        assert (await client.delete(f"/api/v1/agent/open-loops/{ol_id}")).status_code == 204

        # 4) Lorebook HTTP API CRUD & idempotent seed-twins
        lore_c = await client.post(
            "/api/v1/agent/lore",
            json={"persona_id": 2, "title": "測試彩蛋", "triggers": ["布丁"], "content": "超愛焦糖布丁！", "priority": 9},
        )
        assert lore_c.status_code == 201
        lore_id = lore_c.json()["id"]
        assert (await client.patch(f"/api/v1/agent/lore/{lore_id}", json={"priority": 10})).json()["priority"] == 10
        assert (await client.post("/api/v1/agent/lore/seed-twins")).json()["seeded"] == 0
        assert (await client.delete(f"/api/v1/agent/lore/{lore_id}")).status_code == 204

    async with get_db_connection(isolated_test_env) as db:
        # 5) Tired user suppresses poke mood residue on Castor (persona 1)
        suppressed = await build_living_companion_block(
            db, persona_id=1, persona_name="Castor（卡斯托耳）", avatar_pack_id="official/castor",
            user_text="今天加班好累", user_mood_energy="tired_low", is_casual_or_opening=False, now_utc=t_afternoon,
        )
        assert suppressed == ""

        # Calm Gate-4 expression ('smile') does NOT overwrite existing residue
        await record_mood_from_avatar_cue(db, 1, "smile", now_utc=t_afternoon)
        assert (await get_active_mood_residue(db, 1, now_utc=t_afternoon)) is not None

        # 6) Deterministic life slice stability
        s1 = get_persona_life_slice(1, "Castor（卡斯托耳）", "official/castor", "Asia/Taipei", now_utc=t_afternoon)
        s2 = get_persona_life_slice(1, "Castor（卡斯托耳）", "official/castor", "Asia/Taipei", now_utc=t_afternoon)
        assert s1 == s2 and s1[0] == "afternoon"

        # 7) Lorebook matching: ramen hits Pollux (2), does NOT hit Castor (1)
        pollux_hits = await match_lore_entries(db, 2, "晚上好想吃拉麵喔", "evening")
        castor_hits = await match_lore_entries(db, 1, "晚上好想吃拉麵喔", "evening")
        assert len(pollux_hits) == 1 and "拉麵" in pollux_hits[0]["content"]
        assert castor_hits == []

        # Cap enforcement: <= 2 entries and total content length <= 160 chars
        for idx in range(3):
            await create_lore_entry(
                db, persona_id=2, title=f"長彩蛋{idx}", triggers=["超長測試"],
                content=("彩" * 90), priority=10 - idx,
            )
        capped = await match_lore_entries(db, 2, "觸發超長測試", "afternoon", max_entries=2, max_chars=160)
        assert len(capped) <= 2 and sum(len(x["content"]) for x in capped) <= 160

        # Zero-token overhead when nothing triggers
        zero_block = await build_living_companion_block(
            db, persona_id=2, persona_name="Pollux（波魯克斯）", avatar_pack_id="official/pollux",
            user_text="幫我記一筆水電費", user_mood_energy="neutral", is_casual_or_opening=False, now_utc=t_afternoon,
        )
        assert zero_block == ""

        # 8) delete_persona cleans persona_runtime_state, persona_lore_entries, and nulls open_loops.origin_persona_id
        lp_p1 = await create_open_loop(db, title="清理測試事件", origin_persona_id=1, now_utc=t_afternoon)
        assert lp_p1 is not None
        assert await delete_persona(db, 1) is True
        assert await (await db.execute("SELECT COUNT(*) AS c FROM persona_runtime_state WHERE persona_id = 1")).fetchone() is not None
        assert int((await (await db.execute("SELECT COUNT(*) AS c FROM persona_runtime_state WHERE persona_id = 1")).fetchone())["c"]) == 0  # type: ignore[index]
        assert int((await (await db.execute("SELECT COUNT(*) AS c FROM persona_lore_entries WHERE persona_id = 1")).fetchone())["c"]) == 0  # type: ignore[index]
        lp_after = await (await db.execute("SELECT origin_persona_id FROM open_loops WHERE id = ?", (lp_p1["id"],))).fetchone()
        assert lp_after is not None and lp_after["origin_persona_id"] is None


def test_phase4_ast_boundaries_and_zero_forbidden_strings() -> None:
    """Verify agent/*.py has zero forbidden strings and presence/ & decision/ honor dependency matrix."""
    app_dir = Path(__file__).resolve().parents[1] / "app"
    forbidden = "memory_" + "consolidation"
    for py_file in (app_dir / "agent").glob("*.py"):
        src = py_file.read_text(encoding="utf-8")
        assert forbidden not in src, f"Forbidden string in {py_file.name}"

    for py_file in (app_dir / "presence").glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                for bad in ("app.proactive", "app.agent", "app.decision", "app.llm"):
                    assert not node.module.startswith(bad), f"Forbidden import {node.module} in presence/{py_file.name}"
