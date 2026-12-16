"""Tests for Milestone 13B-1: Option B context guard, diary margin feedback, Discord reactions, L4 dreaming, 5-layer prompt."""

import ast
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from app.agent.memory import upsert_profile_fact
from app.agent.persona import build_system_prompt
from app.agent.schemas import ProfileFactUpsertRequest
from app.channels.discord.message_handler import (
    _BOT_MESSAGE_CACHE,
    handle_discord_raw_reaction_add,
    record_bot_message,
)
from app.core.database import get_db_connection, init_db
from app.diary.schemas import DiaryEntryCreate
from app.diary.service import create_diary_entry
from app.llm.base import LLMResponse
from app.main import app
from app.memory_consolidation.digest import generate_daily_auto_digest
from app.memory_consolidation.dreamer import get_consolidation_status, run_consolidation
from app.memory_consolidation.store import get_memory_overview
from app.proactive.schemas import ProactiveConfigUpdate, ProactiveRuleCreate
from app.proactive.service import (
    create_proactive_rule,
    trigger_proactive_rule,
    update_proactive_config,
)
from app.scheduler.pomodoro import pomodoro_manager
from fastapi.testclient import TestClient


class _MockWorkerLLM:
    """Deterministic mock LLM counting calls and returning canned responses."""

    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.call_count = 0

    async def chat(self, messages: list[dict[str, object]], tools: object = None, temperature: float = 0.7) -> LLMResponse:
        self.call_count += 1
        return LLMResponse(content=self.reply)


@pytest.mark.asyncio
async def test_option_b_desk_context_guard_and_l1_rules(isolated_test_env: Path) -> None:
    """Verify desk_only silencing on busy schedules, whitelist pass, L1 override priority, and Pomodoro silence."""
    await init_db(isolated_test_env)
    fixed_utc = datetime(2026, 12, 16, 7, 0, 0, tzinfo=UTC)  # 15:00 Asia/Taipei
    mock_llm = _MockWorkerLLM("記得喝杯水喔！")

    async with get_db_connection(isolated_test_env) as db:
        await update_proactive_config(
            db,
            ProactiveConfigUpdate(
                proactive_enabled=True,
                quiet_start="23:00",
                quiet_end="08:00",
                desk_whitelist_keywords="寫程式,圖書館,coding",
            ),
        )
        rule = await create_proactive_rule(
            db,
            ProactiveRuleCreate(
                name="桌前喝水提醒",
                rule_type="hydration",
                trigger_type="interval",
                interval_minutes=60,
                enabled=True,
                desk_only=True,
            ),
        )

        # 1. Busy non-whitelisted schedule "瓦城聚餐" -> silent skip, ZERO LLM calls, ZERO notifications
        await db.execute(
            """
            INSERT INTO schedule_items (kind, title, start_at, end_at, status)
            VALUES ('schedule', '瓦城聚餐', '2026-12-16T14:30:00+08:00', '2026-12-16T16:00:00+08:00', 'pending')
            """
        )
        await db.commit()
        with patch("app.proactive.service.get_llm_client_for_provider", AsyncMock(return_value=mock_llm)):
            res_busy = await trigger_proactive_rule(db, rule.id, force=False, now_utc=fixed_utc)
        assert res_busy is not None
        assert res_busy.status == "skipped"
        assert res_busy.skipped_reason == "busy_in_schedule: 瓦城聚餐"
        assert mock_llm.call_count == 0
        notif_cnt = await (await db.execute("SELECT COUNT(*) AS cnt FROM notifications")).fetchone()
        assert int(notif_cnt["cnt"]) == 0  # type: ignore[index]

        # 2. System whitelist "寫程式" -> allowed & triggers
        await db.execute("UPDATE schedule_items SET title = '寫程式開發'")
        await db.commit()
        with patch("app.proactive.service.get_llm_client_for_provider", AsyncMock(return_value=mock_llm)):
            res_desk = await trigger_proactive_rule(db, rule.id, force=False, now_utc=fixed_utc)
        assert res_desk is not None and res_desk.status == "triggered"
        assert mock_llm.call_count == 1

        # 3. L1 away_schedule_keywords="圖書館" MUST override system whitelist containing "圖書館"
        await upsert_profile_fact(
            db,
            ProfileFactUpsertRequest(category="proactive", fact_key="away_schedule_keywords", fact_value="圖書館"),
        )
        await db.execute("UPDATE schedule_items SET title = '圖書館看書'")
        await db.commit()
        with patch("app.proactive.service.get_llm_client_for_provider", AsyncMock(return_value=mock_llm)):
            res_away = await trigger_proactive_rule(db, rule.id, force=False, now_utc=fixed_utc)
        assert res_away is not None and res_away.status == "skipped"
        assert res_away.skipped_reason == "busy_in_schedule: 圖書館看書"
        assert mock_llm.call_count == 1

        # 4. L1 desk_work_keywords="咖啡廳自習" -> allowed
        await upsert_profile_fact(
            db,
            ProfileFactUpsertRequest(category="proactive", fact_key="desk_work_keywords", fact_value="咖啡廳自習"),
        )
        await db.execute("UPDATE schedule_items SET title = '咖啡廳自習'")
        await db.commit()
        with patch("app.proactive.service.get_llm_client_for_provider", AsyncMock(return_value=mock_llm)):
            res_l1_desk = await trigger_proactive_rule(db, rule.id, force=False, now_utc=fixed_utc)
        assert res_l1_desk is not None and res_l1_desk.status == "triggered"
        assert mock_llm.call_count == 2

        # 5. Pomodoro running -> silent skip
        try:
            pomodoro_manager.reset()
            pomodoro_manager.status = "running"
            pomodoro_manager.task_title = "專注寫程式"
            pomodoro_manager.started_at = datetime.now(UTC).isoformat()
            pomodoro_manager.duration_sec = 1500
            with patch("app.proactive.service.get_llm_client_for_provider", AsyncMock(return_value=mock_llm)):
                res_pomo = await trigger_proactive_rule(db, rule.id, force=False, now_utc=fixed_utc)
            assert res_pomo is not None and res_pomo.status == "skipped"
            assert res_pomo.skipped_reason == "pomodoro_running"
            assert mock_llm.call_count == 2
        finally:
            pomodoro_manager.reset()


@pytest.mark.asyncio
async def test_diary_standalone_feedback_preserves_original_and_auto_digest_is_silent(
    isolated_test_env: Path,
) -> None:
    """Verify POST /diary/{id}/feedback never mutates original text and auto_digest stays silent."""
    await init_db(isolated_test_env)
    original_content = "今天跑完步覺得頭腦清晰很多，晚上還煮了番茄蛋麵。"
    mock_fb_llm = _MockWorkerLLM("看你跑完步心情這麼輕盈真好，番茄蛋麵聽起來也超香！")
    mock_digest_llm = _MockWorkerLLM("昨天專注推進了 M13B，也順利完成了晚間排程。")

    async with get_db_connection(isolated_test_env) as db:
        entry = await create_diary_entry(
            db,
            DiaryEntryCreate(
                entry_date="2026-12-16",
                title="運動與下廚",
                mood="happy",
                content=original_content,
                source="web",
            ),
        )
        # Seed activity for yesterday so auto_digest generates silently
        await db.execute(
            "INSERT INTO schedule_items (kind, title, start_at, status) VALUES ('schedule', '讀書計畫', '2026-12-15T10:00:00+08:00', 'done')"
        )
        await db.commit()
        with patch("app.memory_consolidation.digest.get_llm_client_for_provider", AsyncMock(return_value=mock_digest_llm)):
            created_first = await generate_daily_auto_digest(db, "2026-12-15")
            created_second = await generate_daily_auto_digest(db, "2026-12-15")
        assert created_first is True
        assert created_second is False

        auto_row = await (
            await db.execute("SELECT source, content FROM diary_entries WHERE entry_date = '2026-12-15'")
        ).fetchone()
        assert auto_row is not None and str(auto_row["source"]) == "auto_digest"
        notif_cnt = await (await db.execute("SELECT COUNT(*) AS cnt FROM notifications")).fetchone()
        assert int(notif_cnt["cnt"]) == 0  # type: ignore[index]

    with TestClient(app) as client:
        with patch("app.diary.feedback.get_llm_client_for_provider", AsyncMock(return_value=mock_fb_llm)):
            resp = client.post(f"/api/v1/diary/{entry.id}/feedback")
        assert resp.status_code == 200
        body = resp.json()
        assert body["content"] == original_content
        assert body["title"] == "運動與下廚"
        assert "番茄蛋麵" in body["agent_feedback"]
        assert body["feedback_updated_at"] is not None


@pytest.mark.asyncio
async def test_discord_reaction_signal_allowlist_and_cache(isolated_test_env: Path) -> None:
    """Verify allowlisted user emoji reaction writes interaction_signals; non-allowlisted user ignored."""
    await init_db(isolated_test_env)
    _BOT_MESSAGE_CACHE.clear()
    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('discord_allowed_user_id', '123456', 0)"
        )
        await db.commit()

    record_bot_message("999001", 42, "你今天喝水了嗎？小心變仙人掌喔")
    fake_client = SimpleNamespace(user=SimpleNamespace(id=888888))

    ok_allowed = await handle_discord_raw_reaction_add(
        fake_client,
        SimpleNamespace(user_id=123456, message_id=999001, emoji="😂"),
    )
    ok_stranger = await handle_discord_raw_reaction_add(
        fake_client,
        SimpleNamespace(user_id=777777, message_id=999001, emoji="😡"),
    )
    assert ok_allowed is True
    assert ok_stranger is False

    async with get_db_connection(isolated_test_env) as db:
        rows = await (await db.execute("SELECT * FROM interaction_signals")).fetchall()
        assert len(rows) == 1
        assert str(rows[0]["signal_type"]) == "discord_reaction"
        assert int(rows[0]["message_id"]) == 42
        assert str(rows[0]["discord_message_id"]) == "999001"
        assert str(rows[0]["signal_value"]) == "😂"
        assert int(rows[0]["processed"]) == 0


@pytest.mark.asyncio
async def test_l4_dreaming_pipeline_protects_user_explicit_and_enforces_cooldown(
    isolated_test_env: Path,
) -> None:
    """Verify L4 dreaming writes brief/people/policies/facts, protects user_explicit, advances watermark, enforces 4h cooldown."""
    await init_db(isolated_test_env)
    t0 = datetime(2026, 12, 16, 19, 30, 0, tzinfo=UTC)

    async with get_db_connection(isolated_test_env) as db:
        # Seed user_explicit L1 fact & relationship policy that MUST NEVER be overwritten
        await upsert_profile_fact(
            db,
            ProfileFactUpsertRequest(category="finance", fact_key="default_wallet", fact_value="Cash Wallet"),
        )
        await db.execute(
            """
            INSERT INTO relationship_policies (policy_key, category, instruction, source, confidence, active)
            VALUES ('tone_rule', 'style', '保持簡短精準', 'user_explicit', 1.0, 1)
            """
        )
        await db.execute("INSERT INTO conversations (id, title, channel) VALUES (1, '2026-12-16 對話', 'main')")
        await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (1, 'user', '今天和小華一起寫程式，超累')")
        await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (1, 'assistant', '辛苦啦！先伸展一下吧')")
        await db.execute(
            """
            INSERT INTO interaction_signals (signal_type, message_id, discord_message_id, signal_value, context_snippet, processed)
            VALUES ('discord_reaction', 2, '999002', '😂', '辛苦啦！先伸展一下吧', 0)
            """
        )
        await db.commit()

        dream_json = json.dumps(
            {
                "facts": [
                    {"category": "finance", "fact_key": "default_wallet", "fact_value": "EVIL OVERWRITE", "confidence": 0.99},
                    {"category": "habit", "fact_key": "evening_energy", "fact_value": "晚上寫程式容易累", "fact_type": "fact", "confidence": 0.8},
                ],
                "people": [
                    {"name": "小華", "aliases": ["華仔"], "relationship": "同事", "summary": "一起開發專案的好夥伴"},
                ],
                "brief_md": "近期持續推進專案開發，" + ("進展順利。" * 150),
                "policies": [
                    {"policy_key": "tone_rule", "category": "style", "instruction": "EVIL POLICY OVERWRITE", "confidence": 0.99},
                    {"policy_key": "playful_banter", "category": "banter", "instruction": "輕鬆聊天時可以適度幽默吐槽，疲憊時溫柔承接", "confidence": 0.85},
                ],
            },
            ensure_ascii=False,
        )
        mock_llm = _MockWorkerLLM(f"```json\n{dream_json}\n```")

        with patch("app.memory_consolidation.dreamer.get_llm_client_for_provider", AsyncMock(return_value=mock_llm)):
            res = await run_consolidation(db, force=False, now_utc=t0)

        assert res.status == "completed"
        assert res.brief_updated is True
        assert res.people_upserted == 1
        assert res.facts_upserted == 1  # user_explicit skipped, evening_energy added
        assert res.policies_upserted == 1  # user_explicit skipped, playful_banter added
        assert res.signals_processed == 1
        assert res.new_watermark_message_id >= 2

        # Verify user_explicit protection
        wallet_row = await (
            await db.execute("SELECT fact_value, source FROM user_profile_facts WHERE fact_key = 'default_wallet'")
        ).fetchone()
        assert wallet_row is not None
        assert str(wallet_row["fact_value"]) == "Cash Wallet"
        assert str(wallet_row["source"]) == "user_explicit"

        pol_row = await (
            await db.execute("SELECT instruction, source FROM relationship_policies WHERE policy_key = 'tone_rule'")
        ).fetchone()
        assert pol_row is not None
        assert str(pol_row["instruction"]) == "保持簡短精準"
        assert str(pol_row["source"]) == "user_explicit"

        # Verify brief truncated to <= 600 chars & overview endpoint data
        overview = await get_memory_overview(db)
        assert overview.latest_brief is not None
        assert len(overview.latest_brief.brief_md) <= 600
        assert any(p.name == "小華" for p in overview.people)
        assert any(pol.policy_key == "playful_banter" for pol in overview.policies)

        # Verify signals marked processed & cooldown active within 4 hours
        status_now = await get_consolidation_status(db)
        assert status_now.pending_signals == 0
        assert status_now.watermark_message_id == res.new_watermark_message_id

        res_cool = await run_consolidation(db, force=False, now_utc=t0 + timedelta(hours=1))
        assert res_cool.status == "skipped"
        assert res_cool.reason == "cooldown_active"

        # Add 1 new message and verify force=True bypasses cooldown
        await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (1, 'user', '剛買了一杯熱拿鐵')")
        await db.commit()
        with patch("app.memory_consolidation.dreamer.get_llm_client_for_provider", AsyncMock(return_value=mock_llm)):
            res_forced = await run_consolidation(db, force=True, now_utc=t0 + timedelta(hours=1))
        assert res_forced.status == "completed"


@pytest.mark.asyncio
async def test_system_prompt_injects_five_layers_and_zero_forbidden_imports(
    isolated_test_env: Path,
) -> None:
    """Verify build_system_prompt injects Layer 3/4/5 and agent/ has zero imports of memory_consolidation/."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            "INSERT INTO memory_briefs (brief_md, watermark_message_id, signals_processed) VALUES ('近兩週專注完成 M13B 記憶架構。', 10, 2)"
        )
        await db.execute(
            "INSERT INTO relationship_policies (policy_key, category, instruction, active) VALUES ('warm_tired', 'warmth', '使用者疲憊時以簡短溫柔語氣承接', 1)"
        )
        await db.execute(
            "INSERT INTO people_entities (name, aliases_json, relationship, summary) VALUES ('小明', '[\"阿明\"]', '好友', '常約週末打羽球')"
        )
        await db.commit()

        prompt = await build_system_prompt(db)

    assert "Layer 3 Recent Life Brief" in prompt
    assert "近兩週專注完成 M13B 記憶架構" in prompt
    assert "Layer 5 Relationship & Companion Policies" in prompt
    assert "使用者疲憊時以簡短溫柔語氣承接" in prompt
    assert "Layer 4 Known People & Relationships" in prompt
    assert "小明 (阿明): 好友 — 常約週末打羽球" in prompt

    agent_dir = Path(__file__).resolve().parents[1] / "app" / "agent"
    for py_file in agent_dir.glob("*.py"):
        text = py_file.read_text(encoding="utf-8")
        assert "memory_consolidation" not in text, f"Forbidden reference in {py_file.name}"
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert "memory_consolidation" not in node.module
            elif isinstance(node, ast.Import):
                assert all("memory_consolidation" not in a.name for a in node.names)
