"""Milestone 15F-5B tests: implicit task completion fix, dynamic interest radar, editorial gate, feedback loop & AST."""

import ast
import json
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from app.agent.context_blocks import CORE_TOOL_SAFETY_GUARD_MD
from app.agent.forget_service import execute_forget_plan, plan_forget_memory
from app.agent.persona import create_persona, delete_persona
from app.agent.schemas import PersonaCreateRequest
from app.agent.tool_selector import collect_active_state_locks
from app.core.database import get_db_connection, init_db
from app.core.events import EventBus, NotificationAckedEvent, UserRepliedEvent
from app.decision.prompts import _GATE1_SYSTEM
from app.decision.systemone_adapter import _DOMAIN_SPECS
from app.llm.base import LLMResponse, Message
from app.llm.factory import set_llm_client_override, set_role_llm_client_override
from app.main import app
from app.memory_consolidation.dreamer import run_consolidation
from app.presence.config import update_break_config
from app.presence.engine import presence_engine
from app.presence.schemas import BreakConfigUpdate, PresenceHeartbeatRequest
from app.proactive.interest_feedback import bind_interest_feedback_events
from app.proactive.interest_share import (
    WEB_RADAR_LAST_SHARE_AT_KEY,
    compute_share_cooldown_hours,
    evaluate_interest_share_window,
    run_opportunistic_interest_share,
)
from app.scheduler.pomodoro import pomodoro_manager
from app.web_radar.config import update_web_radar_config
from app.web_radar.interests import (
    is_safe_public_interest_topic,
    list_interest_seeds,
    record_interest_signal,
    record_shared_topic,
    settle_shared_topic_feedback,
)
from app.web_radar.providers import WebSearchExecution
from app.web_radar.schemas import WebRadarConfigUpdate, WebSearchResult
from fastapi.testclient import TestClient

WASAT_ROOT = Path(__file__).resolve().parents[2]


class _ScriptedLLM:
    def __init__(self, responses: list[LLMResponse]) -> None:
        self.responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    async def chat(
        self, messages: Sequence[dict[str, Any] | Message], tools: list[dict[str, Any]] | None = None, temperature: float = 0.7, **_: Any
    ) -> LLMResponse:
        self.calls.append({"messages": list(messages), "tools": tools})
        return self.responses.pop(0) if self.responses else LLMResponse(content="{}", model="mock")


@pytest.mark.asyncio
async def test_1_implicit_task_completion_lock_and_prompts(isolated_test_env: Path) -> None:
    """Implicit completion report auto-locks schedule domain and injects pending todo titles."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        locked0, hints0 = await collect_active_state_locks(db, 1, [], [], user_message="我目前已經發給教授了~")
        assert "schedule" not in locked0
        assert not any("Pending todos:" in h for h in hints0)

        await db.execute(
            "INSERT INTO schedule_items (kind, title, status, created_at) VALUES ('todo', ?, 'pending', datetime('now'))",
            ("整理獵頭對話與職缺JD寄給勝廣教授",),
        )
        await db.commit()

        locked1, hints1 = await collect_active_state_locks(db, 1, [], [], user_message="我目前已經發給教授了~")
        assert "schedule" in locked1
        assert "implicit_task_completion" in hints1
        assert any("Pending todos: [整理獵頭對話與職缺JD寄給勝廣教授]" in h for h in hints1)

        locked2, hints2 = await collect_active_state_locks(db, 1, [], [], user_message="今天天氣不錯耶")
        assert "schedule" not in locked2
        assert any("Pending todos:" in h for h in hints2)

    assert "complete_schedule" in CORE_TOOL_SAFETY_GUARD_MD
    sched_spec = next(spec for spec in _DOMAIN_SPECS if spec[0] == "schedule")
    assert "已寄出" in sched_spec[2] and "已發給" in sched_spec[2]
    assert "已寄出" in _GATE1_SYSTEM and "已發給" in _GATE1_SYSTEM


@pytest.mark.asyncio
async def test_2_pii_guard_dreamer_interest_accumulation_and_safe_forget(isolated_test_env: Path) -> None:
    """PII guard blocks private names/codes; Track-A Dreamer accumulates seeds; Safe Forget cleans them."""
    assert is_safe_public_interest_topic("郊山步道", {"勝廣教授"}) is True
    assert is_safe_public_interest_topic("本地LLM", {"勝廣教授"}) is True
    for bad in ("勝廣教授", "test@mail.com", "https://x.com", "www.abc.tw", "CI061", "0912345678", "信用卡推薦", "保單比較", "A", "這是一個超過十二個字的興趣主題名稱"):
        assert is_safe_public_interest_topic(bad, {"勝廣教授"}) is False, f"Should reject: {bad}"

    await init_db(isolated_test_env)
    now = datetime(2026, 12, 30, 12, 0, tzinfo=UTC)
    async with get_db_connection(isolated_test_env) as db:
        await db.execute("INSERT INTO people_entities (name, aliases_json, relationship, summary) VALUES ('勝廣教授', '[]', '老師', '指導教授')")
        await db.execute("INSERT INTO conversations (id, channel, title, persona_id) VALUES (1, 'main', 'Daily', 1)")
        await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (1, 'user', '剛去爬象山，回家又研究本地LLM')")
        await db.commit()

        # Track A with interest_signals (including 1 event, 1 normal, and 1 blocked private name)
        dream_1 = json.dumps({
            "facts": [], "people": [], "brief_md": "週末爬山並研究模型。",
            "interest_signals": [
                {"topic": "郊山步道", "source_hint": "剛去爬山視野很讚", "is_event": True},
                {"topic": "本地LLM", "source_hint": "想測量化速度", "is_event": False},
            ],
        }, ensure_ascii=False)
        set_role_llm_client_override("worker", _ScriptedLLM([LLMResponse(content=dream_1, model="mock"), LLMResponse(content='{"policies":[]}', model="mock")]))
        res1 = await run_consolidation(db, force=True, now_utc=now)
        assert res1.status == "completed"

        seeds = {s["topic"]: s for s in await list_interest_seeds(db)}
        assert seeds["郊山步道"]["affinity_score"] == 6.5
        assert seeds["本地LLM"]["affinity_score"] == 3.5
        ready_dt = datetime.fromisoformat(seeds["本地LLM"]["ready_after"])
        delta_h = (ready_dt - now).total_seconds() / 3600
        assert 24.0 <= delta_h <= 72.0

        # Repeat mention pushes 郊山步道 past 7.5, and blocked name 勝廣教授 is dropped
        await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (1, 'user', '下週還想再走郊山步道，另跟勝廣教授開會')")
        await db.commit()
        dream_2 = json.dumps({
            "facts": [], "people": [], "brief_md": "持續關注步道。",
            "interest_signals": [
                {"topic": "郊山步道", "source_hint": "規劃下週步道", "is_event": False},
                {"topic": "勝廣教授", "source_hint": "開會", "is_event": False},
            ],
        }, ensure_ascii=False)
        set_role_llm_client_override("worker", _ScriptedLLM([LLMResponse(content=dream_2, model="mock"), LLMResponse(content='{"policies":[]}', model="mock")]))
        res2 = await run_consolidation(db, force=True, now_utc=now + timedelta(hours=6))
        assert res2.status == "completed"
        seeds2 = {s["topic"]: s for s in await list_interest_seeds(db)}
        assert seeds2["郊山步道"]["affinity_score"] == 9.0
        assert "勝廣教授" not in seeds2

        # Backward compatibility: Track A JSON without interest_signals succeeds silently
        await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (1, 'user', '早安')")
        await db.commit()
        set_role_llm_client_override("worker", _ScriptedLLM([LLMResponse(content='{"facts":[],"people":[],"brief_md":"日常早安"}', model="mock"), LLMResponse(content='{"policies":[]}', model="mock")]))
        res3 = await run_consolidation(db, force=True, now_utc=now + timedelta(hours=12))
        assert res3.status == "completed"

        # Two-stage Safe Forget removes matching interest_seeds and shared_topics cleanly
        await record_shared_topic(db, url="https://trail.example.com/1", title="陽明山郊山步道攻略", topic="郊山步道", now_utc=now)
        plan = await plan_forget_memory(db, "郊山步道", now_utc=now)
        assert plan["counts"].get("interest_seeds") == 1
        assert plan["counts"].get("shared_topics") == 1
        exec_res = await execute_forget_plan(db, plan["plan_token"], confirmed=True, now_utc=now)
        assert exec_res["cleaned_verified"] is True
        assert exec_res["deleted_counts"].get("interest_seeds") == 1
        assert exec_res["deleted_counts"].get("shared_topics") == 1
        assert "郊山步道" not in {s["topic"] for s in await list_interest_seeds(db)}
    set_llm_client_override(None)


@pytest.mark.asyncio
async def test_3_opportunistic_share_privacy_editorial_gate_dedupe_and_windows(isolated_test_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify privacy-only query, editorial >=8 gate, fabricated URL block, dedupe, and window guards."""
    await init_db(isolated_test_env)
    now = datetime(2026, 12, 30, 7, 0, tzinfo=UTC)  # 15:00 Asia/Taipei (not quiet hours)
    async with get_db_connection(isolated_test_env) as db:
        await update_web_radar_config(db, WebRadarConfigUpdate(enabled=True, proactive_share_enabled=False, weekly_share_cap=2))
        seed = await record_interest_signal(
            db, topic="郊山步道", source_hint="跟室友去爬山順便聊私人求職", source="user_explicit", now_utc=now - timedelta(hours=2)
        )
        assert seed is not None

        # Default proactive_share_enabled=False -> disabled
        ok0, reason0, _ = await evaluate_interest_share_window(db, now_utc=now)
        assert not ok0 and reason0 == "interest_share_disabled"

        await update_web_radar_config(db, WebRadarConfigUpdate(enabled=True, proactive_share_enabled=True, weekly_share_cap=2))
        # Pomodoro running -> blocked
        prev_pomo_status = pomodoro_manager.status
        pomodoro_manager.status = "running"
        try:
            ok_p, reason_p, _ = await evaluate_interest_share_window(db, now_utc=now)
            assert not ok_p and reason_p == "pomodoro_running"
        finally:
            pomodoro_manager.status = prev_pomo_status

        # Presence away (no fresh heartbeat while host presence enabled) -> blocked
        presence_engine.reset_runtime()
        await update_break_config(db, BreakConfigUpdate(presence_host_enabled=True))
        ok_a, reason_a, _ = await evaluate_interest_share_window(db, now_utc=now)
        assert not ok_a and reason_a == "user_away_from_desk"

        # Relaxed desk window -> allowed
        presence_engine.record_heartbeat(PresenceHeartbeatRequest(idle_sec=40, is_fullscreen=False), now_utc=now)
        ok_r, reason_r, _ = await evaluate_interest_share_window(db, now_utc=now)
        assert ok_r and reason_r == "relaxed_window"

        # Golden window right after completed pomodoro -> allowed even with low idle_sec
        await db.execute(
            "INSERT INTO pomodoro_sessions (task_title, duration_sec, status, started_at, ended_at) VALUES ('專注', 1500, 'completed', ?, ?)",
            ((now - timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ"), (now - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")),
        )
        await db.commit()
        presence_engine.record_heartbeat(PresenceHeartbeatRequest(idle_sec=5, is_fullscreen=False), now_utc=now)
        ok_g, reason_g, _ = await evaluate_interest_share_window(db, now_utc=now)
        assert ok_g and reason_g == "golden_window"

        captured_queries: list[str] = []

        async def _mock_search(_db: Any, query: str, **_: Any) -> WebSearchExecution:
            captured_queries.append(query)
            return WebSearchExecution(
                provider_used="rss_only",
                results=[WebSearchResult(title="台北秋季秘境步道新開幕", url="https://hike.example.com/autumn-trail", snippet="視野開闊交通方便", source="google_news_rss")],
            )

        monkeypatch.setattr("app.proactive.interest_share.perform_web_search", _mock_search)

        # Score 6.5 -> rejected
        set_role_llm_client_override("worker", _ScriptedLLM([LLMResponse(content=json.dumps({"selected_index": 0, "score": 6.5, "reason": "普通", "message": "看看 https://hike.example.com/autumn-trail"}), model="mock")]))
        r_low = await run_opportunistic_interest_share(db, force=False, now_utc=now)
        assert r_low["shared"] is False and r_low["reason"] == "editorial_gate_rejected"
        assert captured_queries[-1] == "郊山步道"
        assert "室友" not in captured_queries[-1] and "求職" not in captured_queries[-1]

        # Clear 24h reject cooldown & test fabricated URL -> blocked
        await db.execute("UPDATE interest_seeds SET cooldown_until = NULL WHERE id = ?", (seed["id"],))
        await db.commit()
        set_role_llm_client_override("worker", _ScriptedLLM([LLMResponse(content=json.dumps({"selected_index": 0, "score": 8.9, "reason": "好", "message": "超酷 https://fake.evil.com/phish"}), model="mock")]))
        r_fake = await run_opportunistic_interest_share(db, force=False, now_utc=now)
        assert r_fake["shared"] is False and r_fake["reason"] == "unverified_url_blocked"

        # Clear cooldown & score 8.8 with real URL -> shared!
        await db.execute("UPDATE interest_seeds SET cooldown_until = NULL WHERE id = ?", (seed["id"],))
        await db.commit()
        set_role_llm_client_override("worker", _ScriptedLLM([LLMResponse(content=json.dumps({"selected_index": 0, "score": 8.8, "reason": "很新鮮", "message": "剛看到這條新步道視野超好|||有空可以去走走 https://hike.example.com/autumn-trail"}), model="mock")]))
        r_ok = await run_opportunistic_interest_share(db, force=False, now_utc=now)
        assert r_ok["shared"] is True and r_ok["url"] == "https://hike.example.com/autumn-trail"

        # 18h share cooldown blocks immediate next window
        ok_cd, reason_cd, _ = await evaluate_interest_share_window(db, now_utc=now + timedelta(hours=2))
        assert not ok_cd and reason_cd == "share_cooldown"

        # Forced re-run with same URL -> deduped (no_fresh_candidates)
        r_dup = await run_opportunistic_interest_share(db, force=True, seed_id=seed["id"], now_utc=now + timedelta(days=4))
        assert r_dup["shared"] is False and r_dup["reason"] == "no_fresh_candidates"

        # Weekly cap reached -> blocked
        await record_shared_topic(db, url="https://hike.example.com/second", title="第二條步道", topic="郊山步道", now_utc=now + timedelta(days=1))
        await db.execute("DELETE FROM app_settings WHERE key = ?", (WEB_RADAR_LAST_SHARE_AT_KEY,))
        await db.execute("UPDATE interest_seeds SET cooldown_until = NULL WHERE id = ?", (seed["id"],))
        await db.commit()
        ok_cap, reason_cap, _ = await evaluate_interest_share_window(db, now_utc=now + timedelta(days=2))
        assert not ok_cap and reason_cap == "weekly_cap_reached"
    presence_engine.reset_runtime()
    set_llm_client_override(None)


@pytest.mark.asyncio
async def test_4_feedback_closed_loop_idempotency_and_30d_cooldown(isolated_test_env: Path) -> None:
    """Positive feedback boosts +1.5 idempotently; 2 consecutive skips drop -3.0 & set 30d cooldown."""
    await init_db(isolated_test_env)
    now = datetime(2026, 12, 30, 10, 0, tzinfo=UTC)
    bus = EventBus()
    bind_interest_feedback_events(bus)

    async with get_db_connection(isolated_test_env) as db:
        seed = await record_interest_signal(db, topic="手沖咖啡", source="user_explicit", now_utc=now)
        assert seed is not None and seed["affinity_score"] == 8.0
        extra_p = await create_persona(db, PersonaCreateRequest(name="臨時夥伴", content_md="# Temp"))
        st1 = await record_shared_topic(
            db, url="https://coffee.example.com/1", title="手沖水溫實測", topic="手沖咖啡",
            persona_id=extra_p.id, notification_id=901, now_utc=now,
        )
        # Positive via NotificationAckedEvent(done) + duplicate event idempotency
        await bus.publish(NotificationAckedEvent(notification_id=901, status="done", channel="web"))
        await bus.publish(NotificationAckedEvent(notification_id=901, status="done", channel="web"))
        await bus.publish(UserRepliedEvent(channel="web", timestamp=int((now + timedelta(minutes=10)).timestamp())))
        row = await (await db.execute("SELECT affinity_score FROM interest_seeds WHERE id = ?", (seed["id"],))).fetchone()
        assert row is not None and float(row["affinity_score"]) == pytest.approx(9.5)

        # Positive via UserRepliedEvent within 2h on fresh unsettled share
        st_reply = await record_shared_topic(
            db, url="https://coffee.example.com/reply", title="磨豆機評測", topic="手沖咖啡", now_utc=now + timedelta(hours=1)
        )
        await bus.publish(UserRepliedEvent(channel="web", timestamp=int((now + timedelta(hours=1, minutes=20)).timestamp())))
        st_chk = await (await db.execute("SELECT feedback_score, feedback_settled FROM shared_topics WHERE id = ?", (st_reply["id"],))).fetchone()
        assert st_chk is not None and int(st_chk["feedback_score"]) == 1 and int(st_chk["feedback_settled"]) == 1

        # 2 consecutive negative feedbacks -> -3.0 & 30d cooldown
        st_n1 = await record_shared_topic(db, url="https://coffee.example.com/n1", title="N1", topic="手沖咖啡", now_utc=now + timedelta(hours=3))
        st_n2 = await record_shared_topic(db, url="https://coffee.example.com/n2", title="N2", topic="手沖咖啡", now_utc=now + timedelta(hours=4))
        assert await settle_shared_topic_feedback(db, shared_topic_id=st_n1["id"], positive=False, now_utc=now + timedelta(hours=3)) is True
        assert await settle_shared_topic_feedback(db, shared_topic_id=st_n2["id"], positive=False, now_utc=now + timedelta(hours=4)) is True
        assert await settle_shared_topic_feedback(db, shared_topic_id=st_n2["id"], positive=False, now_utc=now + timedelta(hours=4)) is False
        row_after = await (await db.execute("SELECT affinity_score, cooldown_until FROM interest_seeds WHERE id = ?", (seed["id"],))).fetchone()
        assert row_after is not None and float(row_after["affinity_score"]) == pytest.approx(7.0)
        cd_dt = datetime.fromisoformat(str(row_after["cooldown_until"]))
        assert 29.9 <= (cd_dt - (now + timedelta(hours=4))).total_seconds() / 86400 <= 30.1

        # delete_persona nullifies shared_topics.persona_id cleanly
        assert await delete_persona(db, extra_p.id) is True
        st1_row = await (await db.execute("SELECT persona_id FROM shared_topics WHERE id = ?", (st1["id"],))).fetchone()
        assert st1_row is not None and st1_row["persona_id"] is None


def test_5_interest_rest_api_and_ast_boundaries(isolated_test_env: Path) -> None:
    """Verify REST CRUD for config/interests and strict AST module dependency boundaries."""
    with TestClient(app) as client:
        cfg = client.get("/api/v1/web-radar/config")
        assert cfg.status_code == 200
        assert cfg.json()["proactive_share_enabled"] is False
        assert cfg.json()["weekly_share_cap"] == 3

        upd = client.put("/api/v1/web-radar/config", json={"proactive_share_enabled": True, "weekly_share_cap": 5})
        assert upd.status_code == 200 and upd.json()["proactive_share_enabled"] is True and upd.json()["weekly_share_cap"] == 5

        bad = client.post("/api/v1/web-radar/interests", json={"topic": "CI061"})
        assert bad.status_code == 400
        bad_url = client.post("/api/v1/web-radar/interests", json={"topic": "www.a.tw"})
        assert bad_url.status_code == 400

        created = client.post("/api/v1/web-radar/interests", json={"topic": "獨立遊戲"})
        assert created.status_code == 201 and created.json()["affinity_score"] == 8.0
        sid = created.json()["id"]

        patched = client.patch(f"/api/v1/web-radar/interests/{sid}", json={"muted": True})
        assert patched.status_code == 200 and patched.json()["muted"] is True

        listed = client.get("/api/v1/web-radar/interests")
        assert listed.status_code == 200 and any(s["topic"] == "獨立遊戲" for s in listed.json()["seeds"])

        assert client.delete(f"/api/v1/web-radar/interests/{sid}").status_code == 204

    app_dir = WASAT_ROOT / "backend" / "app"

    def _imports(directory: Path) -> set[str]:
        found: set[str] = set()
        for py in directory.rglob("*.py"):
            tree = ast.parse(py.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    found.update(a.name for a in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    found.add(node.module)
        return found

    for imp in _imports(app_dir / "web_radar"):
        if imp.startswith("app."):
            assert imp.startswith(("app.core", "app.web_radar")), f"Forbidden import in web_radar/: {imp}"
    for imp in _imports(app_dir / "decision"):
        if imp.startswith("app."):
            assert imp.startswith(("app.core", "app.llm", "app.decision")), f"Forbidden import in decision/: {imp}"
    for imp in _imports(app_dir / "scheduler"):
        if imp.startswith("app."):
            assert imp.startswith(("app.core", "app.scheduler")), f"Forbidden import in scheduler/: {imp}"
    assert not any(i.startswith(("app.decision", "app.llm")) for i in _imports(app_dir / "presence"))
    for py in (app_dir / "agent").glob("*.py"):
        assert "memory_consolidation" not in py.read_text(encoding="utf-8"), f"Forbidden string in {py.name}"


@pytest.mark.asyncio
async def test_6_unlimited_weekly_cap_and_dynamic_cooldown(isolated_test_env: Path) -> None:
    """weekly_share_cap=0 skips weekly cap even with >=10 shares; 14/21 shorten cooldown to 8h/5h."""
    assert compute_share_cooldown_hours(0) == 4
    assert compute_share_cooldown_hours(3) == 18
    assert compute_share_cooldown_hours(5) == 18
    assert compute_share_cooldown_hours(7) == 17
    assert compute_share_cooldown_hours(14) == 8
    assert compute_share_cooldown_hours(21) == 5
    assert compute_share_cooldown_hours(50) == 3

    await init_db(isolated_test_env)
    now = datetime(2026, 12, 30, 7, 0, tzinfo=UTC)  # 15:00 Asia/Taipei
    presence_engine.reset_runtime()
    async with get_db_connection(isolated_test_env) as db:
        await update_web_radar_config(
            db, WebRadarConfigUpdate(enabled=True, proactive_share_enabled=True, weekly_share_cap=0)
        )
        await record_interest_signal(db, topic="獨立遊戲", source="user_explicit", now_utc=now - timedelta(hours=2))
        for i in range(11):
            await record_shared_topic(
                db, url=f"https://indie.example.com/item-{i}", title=f"獨立遊戲 {i}", topic="獨立遊戲",
                now_utc=now - timedelta(hours=10 + i),
            )
        # 11 shares in last 7 days still allowed when weekly_share_cap == 0
        ok_unlim, reason_unlim, _ = await evaluate_interest_share_window(db, now_utc=now)
        assert ok_unlim is True and reason_unlim == "relaxed_window"

        # Dynamic cooldown: weekly_share_cap=14 -> 8h cooldown
        await update_web_radar_config(
            db, WebRadarConfigUpdate(enabled=True, proactive_share_enabled=True, weekly_share_cap=14)
        )
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES (?, ?, 0)",
            (WEB_RADAR_LAST_SHARE_AT_KEY, (now - timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M:%SZ")),
        )
        await db.commit()
        ok_cd6, reason_cd6, _ = await evaluate_interest_share_window(db, now_utc=now)
        assert not ok_cd6 and reason_cd6 == "share_cooldown"

        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES (?, ?, 0)",
            (WEB_RADAR_LAST_SHARE_AT_KEY, (now - timedelta(hours=9)).strftime("%Y-%m-%dT%H:%M:%SZ")),
        )
        await db.commit()
        ok_cd9, reason_cd9, _ = await evaluate_interest_share_window(db, now_utc=now)
        assert ok_cd9 is True and reason_cd9 == "relaxed_window"

        # Dynamic cooldown: weekly_share_cap=21 -> 5h cooldown
        await update_web_radar_config(
            db, WebRadarConfigUpdate(enabled=True, proactive_share_enabled=True, weekly_share_cap=21)
        )
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES (?, ?, 0)",
            (WEB_RADAR_LAST_SHARE_AT_KEY, (now - timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M:%SZ")),
        )
        await db.commit()
        ok_cd21, reason_cd21, _ = await evaluate_interest_share_window(db, now_utc=now)
        assert ok_cd21 is True and reason_cd21 == "relaxed_window"

    with TestClient(app) as client:
        r0 = client.put("/api/v1/web-radar/config", json={"weekly_share_cap": 0})
        assert r0.status_code == 200 and r0.json()["weekly_share_cap"] == 0
        r21 = client.put("/api/v1/web-radar/config", json={"weekly_share_cap": 21})
        assert r21.status_code == 200 and r21.json()["weekly_share_cap"] == 21
        r_bad = client.put("/api/v1/web-radar/config", json={"weekly_share_cap": 51})
        assert r_bad.status_code == 422
