"""Milestone 13D.1 (v0.11.1) regression tests for BUG-021 through BUG-028 and safe memory cleanup."""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from app.agent.forget_service import execute_forget_plan, plan_forget_memory
from app.agent.history import load_history_messages
from app.agent.hybrid_search import hybrid_search_memories
from app.agent.memory import (
    format_l1_profile_markdown,
    list_profile_facts,
    upsert_profile_fact,
)
from app.agent.schemas import ProfileFactUpsertRequest
from app.agent.vector_index import reindex_all_memories
from app.core.database import get_db_connection, init_db
from app.core.events import BreakTriggeredEvent, EventBus, ProactiveMessageEvent
from app.diary.schemas import DiaryEntryCreate
from app.diary.service import create_diary_entry
from app.llm.base import LLMConfigurationError, LLMResponse
from app.llm.factory import set_llm_client_override
from app.llm.openai_client import OpenAICompatibleClient
from app.llm.roles import resolve_role_endpoint
from app.llm.text_utils import strip_think_tags
from app.memory_consolidation.cleanup import run_safe_memory_cleanup
from app.memory_consolidation.context_loader import safe_truncate
from app.memory_consolidation.crud import update_policy
from app.memory_consolidation.digest import (
    aggregate_notification_summaries,
    generate_daily_auto_digest,
)
from app.memory_consolidation.dreamer import get_consolidation_status, run_consolidation
from app.memory_consolidation.scheduler import check_and_run_startup_consolidation
from app.memory_consolidation.schemas import (
    ConsolidationCleanupRequest,
    PolicyUpdateRequest,
)
from app.memory_consolidation.store import apply_inferred_policies
from app.presence.config import update_break_config
from app.presence.engine import PresenceBreakEngine
from app.presence.schemas import BreakConfigUpdate
from app.proactive.context_guard import evaluate_desk_context_guard
from app.proactive.schemas import ProactiveRuleCreate
from app.proactive.service import (
    create_proactive_rule,
    get_proactive_config,
    trigger_proactive_rule,
)
from openai import BadRequestError


class _StubLLM:
    def __init__(self, reply: str = "", error: Exception | None = None) -> None:
        self.reply = reply
        self.error = error
        self.captured: list[list[dict[str, Any]]] = []

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: Any = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        self.captured.append(messages)
        if self.error is not None:
            raise self.error
        return LLMResponse(content=self.reply, tool_calls=[], model="mock-worker")


@pytest.mark.asyncio
async def test_bug021_think_strip_temp_retry_empty_key_fallback_and_proactive_isolation(
    isolated_test_env: Path,
) -> None:
    """BUG-021: <think> strip, temp 400 retry, empty app_settings key fallback, proactive error visibility."""
    assert strip_think_tags("<think>internal thoughts</think>\n記得喝水喔！") == "記得喝水喔！"
    assert strip_think_tags("正常回覆不含思考標籤") == "正常回覆不含思考標籤"

    # 1. OpenAICompatibleClient retries without temperature on HTTP 400 unsupported temperature
    attempts: list[dict[str, Any]] = []

    async def _fake_create(**kwargs: Any) -> Any:
        attempts.append(dict(kwargs))
        if "temperature" in kwargs:
            req = httpx.Request("POST", "http://127.0.0.1:9999/v1/chat/completions")
            resp_400 = httpx.Response(400, request=req, json={"error": {"message": "Unsupported parameter: 'temperature'"}})
            raise BadRequestError("Unsupported parameter: 'temperature'", response=resp_400, body=None)
        return SimpleNamespace(
            model="o3-mini",
            choices=[SimpleNamespace(message=SimpleNamespace(content="<think>plan</think>早安！", tool_calls=[]))],
        )

    fake_sdk = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_fake_create)))
    client = OpenAICompatibleClient("http://127.0.0.1:9999/v1", "sk-test", "o3-mini")
    with patch.object(client, "_get_sdk_client", return_value=fake_sdk):
        resp = await client.chat([{"role": "user", "content": "hi"}], temperature=0.7)
    assert len(attempts) == 2
    assert "temperature" in attempts[0] and "temperature" not in attempts[1]
    assert resp.content == "早安！"

    # 2. Empty llm_api_key in app_settings falls back cleanly to active provider encrypted key
    await init_db(isolated_test_env)
    from app.core.security import encrypt_secret

    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            "INSERT INTO llm_providers (name, provider_mode, base_url, api_key_encrypted, default_model, is_active) "
            "VALUES ('Cloud', 'openai_compatible', 'https://api.example.com/v1', ?, 'gpt-4o', 1)",
            (encrypt_secret("sk-real-provider-key"),),
        )
        await db.execute("INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('llm_api_key', '', 0)")
        await db.commit()
        ep = await resolve_role_endpoint(db, "chat")
        assert ep.api_key == "sk-real-provider-key"

        # 3. Proactive LLM failure writes proactive_last_llm_error & NEVER pollutes shared messages with prompt_hint
        set_llm_client_override(_StubLLM(error=LLMConfigurationError("429 rate limit exceeded")))
        rule = await create_proactive_rule(
            db,
            ProactiveRuleCreate(
                name="喝水提醒",
                rule_type="hydration",
                trigger_type="interval",
                interval_minutes=90,
                prompt_hint="SECRET_INTERNAL_PROMPT_HINT",
                enabled=True,
            ),
        )
        res = await trigger_proactive_rule(db, rule.id, force=True)
        assert res is not None and res.status == "triggered"
        assert res.conversation_id is None and res.message_id is None
        assert "SECRET_INTERNAL_PROMPT_HINT" not in res.content
        msg_cnt = await (await db.execute("SELECT COUNT(*) AS c FROM messages")).fetchone()
        assert int(msg_cnt["c"]) == 0  # type: ignore[index]
        cfg = await get_proactive_config(db)
        assert cfg.last_llm_error is not None and "429" in cfg.last_llm_error


@pytest.mark.asyncio
async def test_bug022_explicit_priority_policy_toggle_dream_alignment_and_cleanup(
    isolated_test_env: Path,
) -> None:
    """BUG-022: L1 explicit priority, policy toggle keeps source, dream injects SOUL/L1/diary, supersede, GC, cleanup."""
    await init_db(isolated_test_env)
    assert "（" not in safe_truncate("這是一段很長的測試文字（這段括號沒有閉合就被截斷了喔喔喔", 18)

    async with get_db_connection(isolated_test_env) as db:
        # 1. Seed 32 auto_inferred facts in 'aaa' category + 1 user_explicit fact in 'zzz' category
        for i in range(32):
            await db.execute(
                "INSERT INTO user_profile_facts (category, fact_key, fact_value, source, status) "
                "VALUES ('aaa', ?, ?, 'auto_inferred', 'active')",
                (f"auto_k_{i}", f"自動值 {i}"),
            )
        await upsert_profile_fact(
            db,
            ProfileFactUpsertRequest(category="zzz", fact_key="manual_rule", fact_value="手動鎖定優先規則"),
        )
        facts = await list_profile_facts(db)
        assert facts[0].fact_key == "manual_rule" and facts[0].source == "user_explicit"
        l1_md = await format_l1_profile_markdown(db)
        assert "manual_rule" in l1_md

        # 2. Toggling active on auto_inferred policy preserves source='auto_inferred'
        cur = await db.execute(
            "INSERT INTO relationship_policies (policy_key, category, instruction, source, confidence, active) "
            "VALUES ('auto_p1', 'style', '自動策略', 'auto_inferred', 0.8, 1)"
        )
        pid = int(cur.lastrowid or 1)
        await db.commit()
        toggled = await update_policy(db, pid, PolicyUpdateRequest(active=False))
        assert toggled is not None and toggled.active is False and toggled.source == "auto_inferred"

        # 3. Overflow GC trims paused auto_inferred policies to <= 5 while keeping user_explicit
        await db.execute(
            "INSERT INTO relationship_policies (policy_key, category, instruction, source, confidence, active) "
            "VALUES ('manual_p', 'boundary', '手動規則', 'user_explicit', 1.0, 1)"
        )
        await db.commit()
        batch = [
            {"policy_key": f"gen_pol_{i}", "category": "style", "instruction": f"規則 {i}", "confidence": 0.5 + i * 0.02}
            for i in range(16)
        ]
        await apply_inferred_policies(db, batch, max_active=8, max_paused_auto=5)
        paused_cnt = await (
            await db.execute("SELECT COUNT(*) AS c FROM relationship_policies WHERE active = 0 AND source = 'auto_inferred'")
        ).fetchone()
        assert int(paused_cnt["c"]) <= 5  # type: ignore[index]

        # 4. Dreaming injects SOUL, existing L1, and manual diaries -> extracts people & supersedes old key
        await create_diary_entry(
            db,
            DiaryEntryCreate(
                entry_date="2026-12-20",
                title="社團聚餐",
                mood="happy",
                content="今天在天文社認識了新朋友林小宇，大家都叫他阿宇，超擅長拍星雲。",
                source="web",
            ),
        )
        dream_out = json.dumps(
            {
                "facts": [{"category": "personal", "fact_key": "book_progress", "fact_value": "讀到第 149 頁", "confidence": 0.9}],
                "supersede_fact_keys": ["auto_k_0", "manual_rule"],
                "people": [{"name": "林小宇", "aliases": ["阿宇"], "relationship": "天文社朋友", "summary": "擅長拍星雲"}],
                "brief_md": "近日參加天文社聚餐並結識林小宇。",
                "policies": [],
            },
            ensure_ascii=False,
        )
        spy = _StubLLM(reply=dream_out)
        with patch("app.memory_consolidation.dreamer.get_llm_client_for_provider", AsyncMock(return_value=spy)):
            run_res = await run_consolidation(db, force=True, now_utc=datetime(2026, 12, 21, 2, 0, tzinfo=UTC))
        assert run_res.status == "completed" and run_res.people_upserted == 1
        sent_user_prompt = spy.captured[0][1]["content"]
        assert "Active SOUL Summary" in sent_user_prompt
        assert "manual_rule" in sent_user_prompt
        assert "林小宇" in sent_user_prompt

        # Verify supersede_fact_keys superseded auto_k_0 but STRICTLY protected user_explicit manual_rule
        st_auto = await (await db.execute("SELECT status FROM user_profile_facts WHERE fact_key = 'auto_k_0'")).fetchone()
        st_man = await (await db.execute("SELECT status FROM user_profile_facts WHERE fact_key = 'manual_rule'")).fetchone()
        assert str(st_auto["status"]) == "superseded"  # type: ignore[index]
        assert str(st_man["status"]) == "active"  # type: ignore[index]

        # 5. One-click safe cleanup never touches user_explicit even if LLM tries to return its ID
        man_fact_id = int((await (await db.execute("SELECT id FROM user_profile_facts WHERE fact_key = 'manual_rule'")).fetchone())["id"])  # type: ignore[index]
        auto_fact_id = int((await (await db.execute("SELECT id FROM user_profile_facts WHERE fact_key = 'auto_k_1'")).fetchone())["id"])  # type: ignore[index]
        man_pol_id = int((await (await db.execute("SELECT id FROM relationship_policies WHERE policy_key = 'manual_p'")).fetchone())["id"])  # type: ignore[index]
        cleanup_llm = _StubLLM(
            reply=json.dumps({"supersede_fact_ids": [man_fact_id, auto_fact_id], "delete_policy_ids": [man_pol_id]})
        )
        with patch("app.memory_consolidation.cleanup.get_llm_client_for_provider", AsyncMock(return_value=cleanup_llm)):
            clean_res = await run_safe_memory_cleanup(
                db,
                ConsolidationCleanupRequest(
                    remove_paused_auto_policies=True,
                    remove_auto_digests=False,
                    semantic_dedupe_with_llm=True,
                ),
            )
        assert clean_res.paused_policies_deleted >= 1
        assert clean_res.facts_superseded == 1
        assert clean_res.policies_deduped == 0
        still_man = await (await db.execute("SELECT status FROM user_profile_facts WHERE id = ?", (man_fact_id,))).fetchone()
        still_pol = await (await db.execute("SELECT id FROM relationship_policies WHERE id = ?", (man_pol_id,))).fetchone()
        assert str(still_man["status"]) == "active" and still_pol is not None  # type: ignore[index]


@pytest.mark.asyncio
async def test_bug023_auto_digest_default_off_and_aggregation(isolated_test_env: Path) -> None:
    """BUG-023: auto_digest defaults to False, startup does not misfire, digest aggregates notifications & skips on LLM failure."""
    await init_db(isolated_test_env)
    agg = aggregate_notification_summaries(
        [("喝水與伸展提醒", "expired")] * 6 + [("喝水與伸展提醒", "done")] * 2
    )
    assert agg == ["喝水與伸展提醒（完成 2／逾時 6）"]

    async with get_db_connection(isolated_test_env) as db:
        st = await get_consolidation_status(db)
        assert st.auto_digest_enabled is False
        await db.execute(
            "INSERT INTO schedule_items (kind, title, start_at, status) VALUES ('schedule', '昨日讀書', '2026-12-20T10:00:00+08:00', 'done')"
        )
        await db.commit()

        # Startup catch-up with auto_digest_enabled=False and no messages/signals/diaries does NOT call run_consolidation
        with patch("app.memory_consolidation.scheduler.run_consolidation", AsyncMock()) as mock_run:
            await check_and_run_startup_consolidation()
            assert mock_run.call_count == 0

        # When auto_digest IS invoked directly and Worker LLM fails, it skips cleanly without ugly fallback entry
        failing_llm = _StubLLM(error=LLMConfigurationError("offline"))
        with patch("app.memory_consolidation.digest.get_llm_client_for_provider", AsyncMock(return_value=failing_llm)):
            created = await generate_daily_auto_digest(db, "2026-12-20")
        assert created is False
        cnt = await (await db.execute("SELECT COUNT(*) AS c FROM diary_entries")).fetchone()
        assert int(cnt["c"]) == 0  # type: ignore[index]


@pytest.mark.asyncio
async def test_bug024_to_bug028_presence_tombstones_history_events_and_guard(
    isolated_test_env: Path,
) -> None:
    """BUG-024..028: non-blocking break & truthful stats, tombstone search/reindex block, orphan tool_calls fix, EventBus isolation, done schedule guard."""
    await init_db(isolated_test_env)

    # BUG-027: EventBus isolates failing subscriber so remaining subscribers still execute
    bus = EventBus()
    delivered: list[str] = []

    async def _bad_handler(_ev: ProactiveMessageEvent) -> None:
        raise RuntimeError("boom")

    async def _good_handler(ev: ProactiveMessageEvent) -> None:
        delivered.append(ev.rule_name)

    bus.subscribe(ProactiveMessageEvent, _bad_handler)
    bus.subscribe(ProactiveMessageEvent, _good_handler)
    await bus.publish(ProactiveMessageEvent(rule_id=1, rule_name="存活測試"))
    assert delivered == ["存活測試"]

    async with get_db_connection(isolated_test_env) as db:
        # BUG-024: Slow BreakTriggeredEvent subscriber must NOT block trigger_break, and countdown expiry keeps notif pending
        slow_bus = EventBus()
        release = asyncio.Event()

        async def _slow_sub(_ev: BreakTriggeredEvent) -> None:
            await release.wait()

        slow_bus.subscribe(BreakTriggeredEvent, _slow_sub)
        engine = PresenceBreakEngine()
        engine.bind_event_bus(slow_bus)
        await update_break_config(db, BreakConfigUpdate(break_engine_enabled=True, break_micro_duration_sec=20))

        t0 = datetime(2026, 12, 21, 3, 0, 0, tzinfo=UTC)
        active = await asyncio.wait_for(engine.trigger_break(db, "micro", now_utc=t0), timeout=1.0)
        assert engine.active_break is not None and active.remaining_sec == 20
        release.set()
        await engine.wait_pending_events()

        # Advance past 20s duration -> break ends, notification stays 'pending' (not artificially 'done')
        await engine.tick(db, now_utc=t0 + timedelta(seconds=25))
        assert engine.active_break is None
        n_row = await (await db.execute("SELECT status FROM notifications WHERE id = ?", (active.notification_id,))).fetchone()
        assert str(n_row["status"]) == "pending"  # type: ignore[index]

        # BUG-025: Safe forget tombstone blocks both reindex_all_memories and hybrid_search_memories
        await db.execute("INSERT INTO conversations (id, title, channel) VALUES (1, 'Chat', 'main')")
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content) VALUES (1, 'user', '秘密專案代號極光計畫的細節非常重要')"
        )
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content) VALUES (1, 'user', '今天天氣真好去公園散步')"
        )
        await db.commit()
        plan = await plan_forget_memory(db, topic="極光計畫")
        exec_res = await execute_forget_plan(db, plan["plan_token"], confirmed=True)
        assert exec_res["cleaned_verified"] is True

        hits = await hybrid_search_memories(db, "極光計畫", limit=5)
        assert hits == []

        with patch("app.agent.vector_index.resolve_embedding_endpoint", AsyncMock(return_value=("http://local/v1", "k", "emb"))), \
             patch("app.agent.vector_index.embed_texts", AsyncMock(return_value=[[0.1, 0.2]])):
            reidx = await reindex_all_memories(db, full_rebuild=True)
        assert reidx.indexed_messages == 1  # only the non-forgotten message was indexed

        # BUG-026: load_history_messages repairs broken assistant(tool_calls) missing tool result
        tc_json = json.dumps([{"id": "call_missing", "type": "function", "function": {"name": "foo", "arguments": "{}"}}])
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content, tool_calls_json) VALUES (1, 'assistant', '', ?)",
            (tc_json,),
        )
        await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (1, 'user', '繼續')")
        await db.commit()
        hist = await load_history_messages(db, 1)
        assert all(not m.get("tool_calls") for m in hist)
        assert any(m["role"] == "user" and "繼續" in m["content"] for m in hist)

        # BUG-028: context_guard ignores schedules already marked status='done'
        now_guard = datetime(2026, 12, 21, 7, 0, 0, tzinfo=UTC)
        await db.execute(
            "INSERT INTO schedule_items (kind, title, start_at, end_at, status) VALUES ('schedule', '外出開會', ?, ?, 'done')",
            ((now_guard - timedelta(minutes=30)).isoformat(), (now_guard + timedelta(minutes=30)).isoformat()),
        )
        await db.commit()
        await update_break_config(db, BreakConfigUpdate(break_engine_enabled=False, presence_host_enabled=False))
        desk_rule = await create_proactive_rule(
            db, ProactiveRuleCreate(name="伸展", rule_type="hydration", trigger_type="interval", interval_minutes=90, desk_only=True)
        )
        allowed, reason = await evaluate_desk_context_guard(db, desk_rule, now_utc=now_guard)
        assert allowed is True and reason is None
