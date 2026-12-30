"""Tests for Milestone 15F-3: Memory Impression, Gentle Decay, Weekly Life Dreaming, and 3-Tier Sampling."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from app.agent.hybrid_search import build_auto_recall_block
from app.agent.memory import format_l1_profile_markdown, upsert_profile_fact
from app.agent.recall_format import apply_gentle_time_decay, format_relative_memory_time
from app.agent.schemas import ProfileFactUpsertRequest
from app.agent.vector_memory import VectorSearchHit
from app.core.database import get_db_connection, init_db
from app.finance.client import FireflyClient, FireflyUnavailableError
from app.llm.base import LLMResponse
from app.llm.openai_client import OpenAICompatibleClient
from app.llm.sampling import (
    SamplingProfile,
    build_supported_sampling_kwargs,
    get_unsupported_sampling_params,
    select_turn_sampling_profile,
)
from app.main import app
from app.memory_consolidation.dreamer import run_consolidation
from app.memory_consolidation.weekly_life import (
    WEEKLY_LIFE_SETTING_KEY,
    get_current_iso_week_key,
    should_collect_weekly_life_summary,
)
from fastapi.testclient import TestClient
from openai import BadRequestError


class _LegacyMockLLM:
    """Mock LLM matching older tests whose chat() only accepts (messages, tools, temperature)."""

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        return LLMResponse(content=f"temp={temperature}", tool_calls=[], model="legacy-mock")


@pytest.mark.asyncio
async def test_auto_recall_gentle_decay_and_impression_formatting(isolated_test_env: Path) -> None:
    """Verify gentle decay floor (>=0.78), natural relative times, zero %/pipes/|||, and <6-char skip."""
    ref_now = datetime(2026, 12, 30, 4, 0, tzinfo=UTC)  # 2026-12-30 12:00 Asia/Taipei

    # 1. Pure decay math: day 0 = 1.0x, day 30 ~ 0.89x, day 365+ >= 0.78x floor
    d0 = apply_gentle_time_decay(1.0, "2026-12-30 04:00:00", ref_now)
    d30 = apply_gentle_time_decay(1.0, "2026-11-30 04:00:00", ref_now)
    d365 = apply_gentle_time_decay(1.0, "2025-12-30 04:00:00", ref_now)
    d2000 = apply_gentle_time_decay(1.0, "2021-07-01 04:00:00", ref_now)
    assert abs(d0 - 1.0) < 1e-6
    assert abs(d30 - 0.89) < 0.005
    assert d365 >= 0.78 and d2000 >= 0.78

    # Relative time labels
    assert format_relative_memory_time("2026-12-30 01:00:00", ref_now, "Asia/Taipei") == "今天"
    assert format_relative_memory_time("2026-12-29 04:00:00", ref_now, "Asia/Taipei") == "昨天"
    assert format_relative_memory_time("2026-12-28 04:00:00", ref_now, "Asia/Taipei") == "前天"
    assert format_relative_memory_time("2026-12-25 04:00:00", ref_now, "Asia/Taipei") == "5 天前"
    assert format_relative_memory_time("2026-12-10 04:00:00", ref_now, "Asia/Taipei") == "2 週前"
    assert format_relative_memory_time("2026-11-15 04:00:00", ref_now, "Asia/Taipei") == "上個月"
    assert format_relative_memory_time("2026-08-15 04:00:00", ref_now, "Asia/Taipei") == "2026年8月"

    # 2. End-to-end build_auto_recall_block formatting and <6-char skip
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            """
            INSERT OR REPLACE INTO app_settings (key, value, is_secret)
            VALUES ('semantic_memory_enabled', 'true', 0),
                   ('semantic_auto_recall_enabled', 'true', 0),
                   ('semantic_auto_recall_top_k', '3', 0),
                   ('semantic_auto_recall_min_score', '0.55', 0),
                   ('timezone', 'Asia/Taipei', 0)
            """
        )
        p_id = (
            await db.execute("INSERT INTO personas (name, content_md, is_active) VALUES ('Castor', '# Castor', 1)")
        ).lastrowid or 1
        c_castor = (
            await db.execute("INSERT INTO conversations (title, channel, persona_id) VALUES ('舊聊', 'web', ?)", (p_id,))
        ).lastrowid or 1
        c_anon = (
            await db.execute("INSERT INTO conversations (title, channel, persona_id) VALUES ('無名', 'web', NULL)")
        ).lastrowid or 2
        c_cur = (
            await db.execute("INSERT INTO conversations (title, channel, persona_id) VALUES ('現在', 'web', ?)", (p_id,))
        ).lastrowid or 3
        await db.commit()

        # <6 chars skips search_vectors entirely
        spy_search = AsyncMock(return_value=[])
        with patch("app.agent.hybrid_search.search_vectors", spy_search):
            short_out = await build_auto_recall_block(db, "好喔", c_cur)
        assert short_out == ""
        assert spy_search.call_count == 0

        now_utc = datetime.now(UTC)
        yesterday_ts = (now_utc - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
        today_ts = now_utc.strftime("%Y-%m-%d %H:%M:%S")
        fake_hits = [
            VectorSearchHit("message", 101, c_castor, "上次聊到京都賞楓|||想再去一次", 0.90, yesterday_ts),
            VectorSearchHit("diary", 202, None, "今天右肩重訓後有點緊繃", 0.88, today_ts),
            VectorSearchHit("message", 103, c_anon, "先前紀錄過喜歡黑咖啡", 0.85, yesterday_ts),
        ]
        with patch("app.agent.hybrid_search.search_vectors", AsyncMock(return_value=fake_hits)):
            recall_md = await build_auto_recall_block(db, "請問我之前聊過京都賞楓或重訓嗎？", c_cur)

    assert "## Recalled Relevant Memories (Auto-Retrieved)" in recall_md
    assert "never mimic their catchphrases" in recall_md
    assert "昨天（與 Castor 聊過）：上次聊到京都賞楓 想再去一次" in recall_md
    assert "今天（日記）：今天右肩重訓後有點緊繃" in recall_md
    assert "昨天（先前聊過）：先前紀錄過喜歡黑咖啡" in recall_md
    assert "%" not in recall_md
    assert "Chat |" not in recall_md
    assert "|||" not in recall_md


@pytest.mark.asyncio
async def test_l1_profile_chinese_grouping_explicit_priority_and_key_retention(
    isolated_test_env: Path,
) -> None:
    """Verify L1 profile formats into Chinese topic groups, puts user_explicit first, and keeps keys."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            """
            INSERT INTO user_profile_facts (category, fact_key, fact_value, source, status)
            VALUES ('health', 'knee_note', '慢跑超過 5 公里膝蓋容易緊', 'auto_inferred', 'active'),
                   ('mystery_cat', 'misc_rule', '週末不接工作電話', 'auto_inferred', 'active')
            """
        )
        await upsert_profile_fact(
            db,
            ProfileFactUpsertRequest(
                category="finance",
                fact_key="transaction_naming_convention",
                fact_value="預設扣款為現金錢包，品項採用「商店:品項」格式",
            ),
        )
        await upsert_profile_fact(
            db,
            ProfileFactUpsertRequest(
                category="personal",
                fact_key="occupation",
                fact_value="軟體工程師",
            ),
        )
        await db.commit()

        md = await format_l1_profile_markdown(db)

    assert "### 個人背景" in md
    assert "### 財務與記帳習慣" in md
    assert "### 健康與運動" in md
    assert "### 其他備忘" in md
    assert "（鍵：`transaction_naming_convention`）" in md
    assert "（鍵：`knee_note`）" in md
    assert "（鍵：`misc_rule`）" in md
    # user_explicit groups appear ahead of auto_inferred-only groups
    assert md.index("### 財務與記帳習慣") < md.index("### 健康與運動")
    assert md.index("### 個人背景") < md.index("### 其他備忘")


def test_enabling_semantic_memory_auto_enables_auto_recall_and_respects_manual_off() -> None:
    """Toggling semantic memory False->True enables auto-recall by default; manual False is respected."""
    with TestClient(app) as client:
        st0 = client.get("/api/v1/agent/memory/semantic/status").json()
        assert st0["enabled"] is False
        assert st0["auto_recall_enabled"] is False

        # Enable semantic memory without specifying auto_recall_enabled -> auto-enabled!
        st1 = client.put("/api/v1/agent/memory/semantic/config", json={"enabled": True}).json()
        assert st1["enabled"] is True
        assert st1["auto_recall_enabled"] is True

        # User explicitly turns auto_recall_enabled OFF -> respected and persisted
        st2 = client.put(
            "/api/v1/agent/memory/semantic/config",
            json={"auto_recall_enabled": False},
        ).json()
        assert st2["enabled"] is True
        assert st2["auto_recall_enabled"] is False

        # Updating another setting while enabled stays True does NOT re-enable auto-recall
        st3 = client.put(
            "/api/v1/agent/memory/semantic/config",
            json={"enabled": True, "auto_recall_top_k": 4},
        ).json()
        assert st3["auto_recall_enabled"] is False
        assert st3["auto_recall_top_k"] == 4


@pytest.mark.asyncio
async def test_dreamer_weekly_life_compression_iso_cursor_and_fail_open(
    isolated_test_env: Path,
) -> None:
    """Verify weekly ISO-week cursor, multi-currency Firefly aggregation, same-week 0-call skip, and fail-open."""
    await init_db(isolated_test_env)
    # 2026-12-28 09:00 Asia/Taipei = 2026-12-28 01:00 UTC (Monday -> 2026-W53)
    monday_utc = datetime(2026, 12, 28, 1, 0, tzinfo=UTC)
    # Sunday night staying up late: Monday 01:00 Asia/Taipei -> logical date is Sunday 2026-12-27 (2026-W52)
    late_sunday_utc = datetime(2026, 12, 27, 17, 0, tzinfo=UTC)
    assert get_current_iso_week_key("Asia/Taipei", late_sunday_utc) == "2026-W52"
    assert get_current_iso_week_key("Asia/Taipei", monday_utc) == "2026-W53"

    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            """
            INSERT OR REPLACE INTO app_settings (key, value, is_secret)
            VALUES ('timezone', 'Asia/Taipei', 0),
                   ('feature_habits_enabled', 'true', 0),
                   ('firefly_base_url', 'http://localhost:18080', 0),
                   ('firefly_api_token', 'test-pat-token', 0)
            """
        )
        # Seed past-7-day activity (2026-12-21 .. 2026-12-27)
        await db.execute(
            "INSERT INTO pomodoro_sessions (task_title, duration_sec, elapsed_sec, status, started_at) "
            "VALUES ('寫程式', 1500, 1500, 'completed', '2026-12-24 10:00:00'), "
            "('讀論文', 1500, 1500, 'completed', '2026-12-26 14:00:00')"
        )
        await db.execute(
            "INSERT INTO schedule_items (kind, title, status, start_at) "
            "VALUES ('todo', '整理報稅', 'done', '2026-12-25 09:00:00'), "
            "('schedule', '看牙醫', 'pending', '2026-12-27 11:00:00')"
        )
        h_id = (
            await db.execute("INSERT INTO habits (name, frequency_type) VALUES ('慢跑', 'daily')")
        ).lastrowid or 1
        await db.execute(
            "INSERT INTO habit_logs (habit_id, log_date, count) VALUES (?, '2026-12-26', 1), (?, '2026-12-27', 1)",
            (h_id, h_id),
        )
        await db.commit()

        should_run, week_key = await should_collect_weekly_life_summary(db, now_utc=monday_utc)
        assert should_run is True and week_key == "2026-W53"

        mock_tx = [
            {
                "attributes": {
                    "transactions": [
                        {"type": "withdrawal", "currency_code": "TWD", "amount": "1200", "category_name": "餐飲"},
                        {"type": "withdrawal", "currency_code": "TWD", "amount": "500", "category_name": "交通"},
                        {"type": "withdrawal", "currency_code": "JPY", "amount": "4500", "category_name": "旅遊"},
                    ]
                }
            }
        ]
        captured_prompts: list[str] = []

        class _FakeDreamLLM:
            async def chat(
                self,
                messages: list[dict[str, Any]],
                tools: list[dict[str, Any]] | None = None,
                temperature: float = 0.3,
            ) -> LLMResponse:
                captured_prompts.append(str(messages[-1]["content"]))
                return LLMResponse(
                    content=json.dumps(
                        {"facts": [], "people": [], "brief_md": "上週專注節奏穩健，也有維持慢跑習慣。"},
                        ensure_ascii=False,
                    )
                )

        mock_list_tx = AsyncMock(return_value=mock_tx)
        with (
            patch.object(FireflyClient, "list_transactions", mock_list_tx),
            patch("app.memory_consolidation.dreamer.get_llm_client_for_role", AsyncMock(return_value=_FakeDreamLLM())),
        ):
            res1 = await run_consolidation(db, force=True, now_utc=monday_utc)

        assert res1.status == "completed"
        assert res1.brief_updated is True
        assert mock_list_tx.call_count == 1
        assert len(captured_prompts) == 1
        prompt_text = captured_prompts[0]
        assert "## Past 7-Day Life Rhythm Summary (For L3 Brief Only)" in prompt_text
        assert "共完成 2 顆番茄鐘，累計專注 50 分鐘" in prompt_text
        assert "慢跑 2 天（連勝 2 天）" in prompt_text
        assert "TWD 支出約 1,700（主要為 餐飲、交通）" in prompt_text
        assert "JPY 支出約 4,500（主要為 旅遊）" in prompt_text

        row = await (
            await db.execute("SELECT value FROM app_settings WHERE key = ?", (WEEKLY_LIFE_SETTING_KEY,))
        ).fetchone()
        assert row is not None and str(row["value"]) == "2026-W53"

        # Same ISO week second run -> should_collect is False and 0 Firefly calls!
        tuesday_utc = monday_utc + timedelta(days=1)
        should_run2, week_key2 = await should_collect_weekly_life_summary(db, now_utc=tuesday_utc)
        assert should_run2 is False and week_key2 == "2026-W53"

        await db.execute("INSERT INTO conversations (title, channel) VALUES ('週二聊', 'web')")
        await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (1, 'user', '今天專注寫測試')")
        await db.commit()
        mock_list_tx.reset_mock()
        with (
            patch.object(FireflyClient, "list_transactions", mock_list_tx),
            patch("app.memory_consolidation.dreamer.get_llm_client_for_role", AsyncMock(return_value=_FakeDreamLLM())),
        ):
            res2 = await run_consolidation(db, force=True, now_utc=tuesday_utc)
        assert res2.status == "completed"
        assert mock_list_tx.call_count == 0
        assert "Past 7-Day Life Rhythm Summary" not in captured_prompts[-1]

        # Next week with Firefly offline/timeout -> fail-open, dreaming still completes!
        next_monday_utc = monday_utc + timedelta(days=7)

        async def _slow_or_offline(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
            raise FireflyUnavailableError("offline")

        await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (1, 'user', '新的一週開始了')")
        await db.commit()
        with (
            patch.object(FireflyClient, "list_transactions", side_effect=_slow_or_offline),
            patch("app.memory_consolidation.dreamer.get_llm_client_for_role", AsyncMock(return_value=_FakeDreamLLM())),
        ):
            res3 = await run_consolidation(db, force=True, now_utc=next_monday_utc)
        assert res3.status == "completed"
        assert "消費趨勢" not in captured_prompts[-1]

        # Also verify timeout fails open cleanly
        next_next_monday = next_monday_utc + timedelta(days=7)

        async def _timeout_tx(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
            await asyncio.sleep(5)
            return []

        await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (1, 'user', '再下一週')")
        await db.commit()
        with (
            patch("app.memory_consolidation.weekly_life.FIREFLY_WEEKLY_TIMEOUT_SEC", 0.02),
            patch.object(FireflyClient, "list_transactions", side_effect=_timeout_tx),
            patch("app.memory_consolidation.dreamer.get_llm_client_for_role", AsyncMock(return_value=_FakeDreamLLM())),
        ):
            res4 = await run_consolidation(db, force=True, now_utc=next_next_monday)
        assert res4.status == "completed"


@pytest.mark.asyncio
async def test_three_tier_sampling_profiles_mock_safety_and_400_cache() -> None:
    """Verify all 4 sampling tiers, legacy Mock safety, and parameter-level HTTP 400 zero-retry cache."""
    # 1. All 4 sampling profiles
    p_decision = select_turn_sampling_profile(
        step=0, used_tools_count=0, active_action_domains_count=2, decision_routed=True
    )
    assert p_decision == SamplingProfile("tool_decision", 0.45, None, None)

    p_wrapup = select_turn_sampling_profile(
        step=1, used_tools_count=1, active_action_domains_count=2, decision_routed=True
    )
    assert p_wrapup == SamplingProfile("tool_wrapup", 0.75, 0.9, None)

    p_casual = select_turn_sampling_profile(
        step=0, used_tools_count=0, active_action_domains_count=0, decision_routed=True
    )
    assert p_casual == SamplingProfile("casual_chat", 0.95, 0.95, 0.3)

    p_balanced = select_turn_sampling_profile(
        step=0, used_tools_count=0, active_action_domains_count=9, decision_routed=False
    )
    assert p_balanced == SamplingProfile("balanced_default", 0.70, None, None)

    # 2. Mock-safe signature inspection never passes top_p/presence_penalty to legacy mocks
    legacy = _LegacyMockLLM()
    kw_legacy = build_supported_sampling_kwargs(legacy.chat, p_casual)
    assert kw_legacy == {"temperature": 0.95}
    resp_legacy = await legacy.chat([{"role": "user", "content": "hi"}], **kw_legacy)
    assert resp_legacy.content == "temp=0.95"

    real_client = OpenAICompatibleClient("http://127.0.0.1:9999/v1", "sk-test", "claude-compat")
    kw_real = build_supported_sampling_kwargs(real_client.chat, p_casual)
    assert kw_real == {"temperature": 0.95, "top_p": 0.95, "presence_penalty": 0.3}

    # 3. End-to-end HTTP 400 sequential strip (presence_penalty -> temperature & top_p conflict) + cache hit!
    attempts: list[dict[str, Any]] = []

    async def _fake_create(**kwargs: Any) -> Any:
        attempts.append(dict(kwargs))
        req = httpx.Request("POST", "http://127.0.0.1:9999/v1/chat/completions")
        if "presence_penalty" in kwargs:
            r400 = httpx.Response(400, request=req, json={"error": {"message": "presence_penalty is not supported"}})
            raise BadRequestError("presence_penalty is not supported", response=r400, body=None)
        if "temperature" in kwargs and "top_p" in kwargs:
            r400 = httpx.Response(
                400,
                request=req,
                json={"error": {"message": "temperature and top_p cannot both be specified for this model"}},
            )
            raise BadRequestError("temperature and top_p cannot both be specified", response=r400, body=None)
        return SimpleNamespace(
            model="claude-compat",
            choices=[SimpleNamespace(message=SimpleNamespace(content="嗨，聊得很開心！", tool_calls=[]))],
        )

    fake_sdk = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_fake_create)))
    with patch.object(real_client, "_get_sdk_client", return_value=fake_sdk):
        r1 = await real_client.chat(
            [{"role": "user", "content": "hi"}],
            temperature=0.95,
            top_p=0.95,
            presence_penalty=0.3,
        )
        assert r1.content == "嗨，聊得很開心！"
        assert len(attempts) == 3  # attempt 1 strips presence_penalty, attempt 2 strips top_p, attempt 3 succeeds
        assert get_unsupported_sampling_params("http://127.0.0.1:9999/v1", "claude-compat") == {
            "presence_penalty",
            "top_p",
        }

        # Second call to same (base_url, model) sends ONLY 1 request without cached unsupported params!
        attempts.clear()
        r2 = await real_client.chat(
            [{"role": "user", "content": "again"}],
            temperature=0.95,
            top_p=0.95,
            presence_penalty=0.3,
        )
        assert r2.content == "嗨，聊得很開心！"
        assert len(attempts) == 1
        assert "temperature" in attempts[0]
        assert "top_p" not in attempts[0]
        assert "presence_penalty" not in attempts[0]
