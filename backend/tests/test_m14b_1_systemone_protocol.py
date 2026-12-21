"""Milestone 14B.1 tests: native System One (/v1/systemone) protocol, auto-detection, negative cooldown, and chat_json compatibility."""

import json
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
import respx
from app.agent.forget_service import plan_forget_memory
from app.agent.memory import upsert_profile_fact
from app.agent.schemas import ProfileFactUpsertRequest
from app.agent.tools import dispatch_agent_tool
from app.core.database import get_db_connection, init_db
from app.core.schedule_verdict_cache import schedule_verdict_cache
from app.decision.schemas import DecisionConfigUpdate
from app.decision.service import (
    decide_turn_routing,
    get_decision_config,
    get_recent_traces,
    update_decision_config,
)
from app.llm.decision_client import (
    normalize_systemone_url,
    resolve_decision_protocol,
)
from app.llm.factory import set_llm_client_override
from app.llm.openai_client import OpenAICompatibleClient
from app.llm.roles import update_model_roles_config
from app.main import app
from app.presence.away_guard import is_in_away_schedule
from app.proactive.context_guard import evaluate_desk_context_guard
from app.proactive.schemas import ProactiveConfigUpdate, ProactiveRuleCreate
from app.proactive.service import create_proactive_rule, update_proactive_config
from fastapi.testclient import TestClient
from openai import AsyncOpenAI

PROXY_BASE = "http://host.docker.internal:4000/v1"


async def _seed_proxy_and_decision_model(db_path: Path, model_name: str) -> None:
    await init_db(db_path)
    async with get_db_connection(db_path) as db:
        cur = await db.execute(
            """
            INSERT INTO llm_providers (name, provider_mode, base_url, api_key_encrypted, default_model, is_active)
            VALUES ('LiteLLM Proxy', 'openai_compatible', ?, '', 'wasat-chat', 1)
            """,
            (PROXY_BASE,),
        )
        pid = int(cur.lastrowid or 1)
        await db.commit()
        await update_model_roles_config(
            db,
            {
                "chat": {"provider_id": pid, "model": "wasat-chat"},
                "decision": {"provider_id": None, "model": model_name},
            },
        )


def test_protocol_resolution_and_url_normalization() -> None:
    """Auto protocol detects decision/nimble/systemone models; URL never duplicates /v1."""
    assert resolve_decision_protocol("auto", "wasat-decision") == "systemone"
    assert resolve_decision_protocol("auto", "bespoke/nimble") == "systemone"
    assert resolve_decision_protocol("auto", "gemini-decision-2") == "systemone"
    assert resolve_decision_protocol("auto", "gpt-4o-mini") == "chat_json"
    assert resolve_decision_protocol("systemone", "gpt-4o-mini") == "systemone"
    assert resolve_decision_protocol("chat_json", "wasat-decision") == "chat_json"

    assert normalize_systemone_url("http://host.docker.internal:4000/v1") == "http://host.docker.internal:4000/v1/systemone"
    assert normalize_systemone_url("http://host.docker.internal:4000") == "http://host.docker.internal:4000/v1/systemone"
    assert normalize_systemone_url("http://host.docker.internal:4000/v1/") == "http://host.docker.internal:4000/v1/systemone"
    assert normalize_systemone_url("http://host.docker.internal:4000/v1/systemone") == "http://host.docker.internal:4000/v1/systemone"


@pytest.mark.asyncio
@respx.mock
async def test_1_systemone_probe_and_gates_1_2_3_with_failure_cooldown(isolated_test_env: Path) -> None:
    """wasat-decision in auto mode hits ONLY /v1/systemone (0 /chat/completions calls) across probe & Gates 1-3."""
    set_llm_client_override(None)
    await _seed_proxy_and_decision_model(isolated_test_env, "wasat-decision")

    chat_route = respx.post(f"{PROXY_BASE}/chat/completions").mock(
        return_value=httpx.Response(404, json={"error": "generateContent not supported"})
    )
    sysone_route = respx.post(f"{PROXY_BASE}/systemone").mock(
        return_value=httpx.Response(200, json={"answers": {"is_expense": {"noul": 0.98}}})
    )

    # 1. Role probe hits ONLY /v1/systemone
    with TestClient(app) as client:
        probe = client.post("/api/v1/settings/model-roles/decision/test")
        assert probe.status_code == 200
        pb = probe.json()
        assert pb["ok"] is True
        assert pb["role"] == "decision"
        assert "System One" in pb["message"]
        assert sysone_route.call_count == 1
        assert chat_route.call_count == 0

        cfg_resp = client.get("/api/v1/decision/config")
        assert cfg_resp.status_code == 200
        assert cfg_resp.json()["api_protocol"] == "auto"
        assert cfg_resp.json()["effective_protocol"] == "systemone"

    # 2. Gate 1: parallel System One turn routing (compound workout + protein expense, tired mood)
    sysone_route.mock(
        return_value=httpx.Response(
            200,
            json={
                "answers": {
                    "domain_finance": {"noul": 0.96},
                    "domain_schedule": {"noul": 0.30},
                    "domain_habit": {"noul": 0.92},
                    "domain_attachment": {"noul": 0.04},
                    "domain_forget": {"noul": 0.01},
                    "domain_diary": {"noul": 0.08},
                    "domain_profile": {"noul": 0.05},
                    "domain_notification": {"noul": 0.02},
                    "domain_memory_search": {"noul": 0.05},
                    "needs_memory_recall": {"noul": 0.12},
                    "user_energy_mood": {"probabilities": [0.08, 0.78, 0.10, 0.04]},
                }
            },
        )
    )
    async with get_db_connection(isolated_test_env) as db:
        decision = await decide_turn_routing(db, user_text="剛練完背又買了 49 元蛋白飲，累爆")
        assert decision.used_fallback is False
        assert set(decision.tool_domains) == {"habit", "finance"}
        assert decision.needs_memory_recall is False
        assert decision.user_mood_energy == "tired_low"
        assert "疲憊" in decision.tone_hint or "溫柔" in decision.tone_hint
        assert chat_route.call_count == 0
        traces = get_recent_traces()
        assert traces and "[systemone]" in traces[0].summary

        # 3. Gate 2: forget consent (0.62 rejected preserving pending token; 0.95 executes)
        await upsert_profile_fact(
            db, ProfileFactUpsertRequest(category="misc", fact_key="secret_k", fact_value="舊記憶XYZ")
        )
        plan = await plan_forget_memory(db, topic="舊記憶XYZ")
        token = str(plan["plan_token"])

        sysone_route.mock(return_value=httpx.Response(200, json={"answers": {"is_unambiguous_consent": {"noul": 0.62}}}))
        rej = await dispatch_agent_tool(
            db,
            "execute_forget_plan",
            {"plan_token": token, "user_explicitly_confirmed": True},
            user_message="嗯…再想想好了",
        )
        assert rej.data["status"] == "rejected_by_decision_guard"
        still_pending = await (await db.execute("SELECT status FROM forget_plans WHERE plan_token = ?", (token,))).fetchone()
        assert still_pending is not None and str(still_pending["status"]) == "pending"

        sysone_route.mock(return_value=httpx.Response(200, json={"answers": {"is_unambiguous_consent": {"noul": 0.95}}}))
        ok = await dispatch_agent_tool(
            db,
            "execute_forget_plan",
            {"plan_token": token, "user_explicitly_confirmed": True},
            user_message="我非常確定，請永久忘記",
        )
        assert ok.data["status"] == "completed"
        assert ok.data["cleaned_verified"] is True
        assert chat_route.call_count == 0

        # 4. Gate 3: desk verdict (0.88 allowed + cached) AND HTTP 500 failure cooldown (negative cache)
        fixed_utc = datetime(2026, 12, 21, 7, 0, 0, tzinfo=UTC)  # 15:00 Asia/Taipei
        await update_proactive_config(db, ProactiveConfigUpdate(proactive_enabled=True, desk_whitelist_keywords="寫程式"))
        rule = await create_proactive_rule(
            db, ProactiveRuleCreate(name="桌前喝水", rule_type="hydration", trigger_type="interval", interval_minutes=60, enabled=True, desk_only=True)
        )
        await db.execute(
            "INSERT INTO schedule_items (kind, title, description, start_at, end_at, status) "
            "VALUES ('schedule', '讀論文做筆記', '準備報 paper', '2026-12-21T14:00:00+08:00', '2026-12-21T16:30:00+08:00', 'pending')"
        )
        await db.commit()

        calls_before_g3 = sysone_route.call_count
        sysone_route.mock(return_value=httpx.Response(200, json={"answers": {"is_desk_work": {"noul": 0.88}}}))
        allowed1, _ = await evaluate_desk_context_guard(db, rule, now_utc=fixed_utc)
        allowed2, _ = await evaluate_desk_context_guard(db, rule, now_utc=fixed_utc)
        away_flag = await is_in_away_schedule(db, now_utc=fixed_utc)
        assert allowed1 is True and allowed2 is True and away_flag is False
        assert sysone_route.call_count == calls_before_g3 + 1

        # Now test HTTP 500 failure cooldown on a new unknown schedule title
        schedule_verdict_cache.clear()
        await db.execute("UPDATE schedule_items SET title = '神秘灰區會議'")
        await db.commit()
        calls_before_fail = sysone_route.call_count
        sysone_route.mock(return_value=httpx.Response(500, text="temporary upstream error"))

        allowed_fail1, reason_fail1 = await evaluate_desk_context_guard(db, rule, now_utc=fixed_utc)
        assert allowed_fail1 is False and reason_fail1 == "busy_in_schedule: 神秘灰區會議"
        assert sysone_route.call_count == calls_before_fail + 1

        # Second call during 10-minute cooldown MUST NOT hit network again!
        allowed_fail2, _ = await evaluate_desk_context_guard(db, rule, now_utc=fixed_utc)
        away_fail2 = await is_in_away_schedule(db, now_utc=fixed_utc)
        assert allowed_fail2 is False and away_fail2 is True
        assert sysone_route.call_count == calls_before_fail + 1
        assert chat_route.call_count == 0


@pytest.mark.asyncio
@respx.mock
async def test_2_standard_chat_model_auto_resolves_to_chat_json_and_protocol_toggle(
    isolated_test_env: Path,
) -> None:
    """General chat model like gpt-4o-mini in auto mode resolves to chat_json and uses /chat/completions."""
    set_llm_client_override(None)
    await _seed_proxy_and_decision_model(isolated_test_env, "gpt-4o-mini")

    chat_route = respx.post(f"{PROXY_BASE}/chat/completions").mock(
        return_value=httpx.Response(
            200,
            json={
                "id": "cmpl-chat-1",
                "object": "chat.completion",
                "created": 1766320000,
                "model": "gpt-4o-mini",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {
                            "role": "assistant",
                            "content": json.dumps({
                                "tool_domains": ["schedule"],
                                "needs_memory_recall": False,
                                "user_mood_energy": "neutral",
                                "tone_hint": "",
                                "target_file_categories": [],
                                "confidence": 0.91,
                            }),
                        },
                    }
                ],
            },
        )
    )
    sysone_route = respx.post(f"{PROXY_BASE}/systemone").mock(
        return_value=httpx.Response(200, json={"answers": {"is_expense": {"noul": 0.5}}})
    )

    def _sdk_with_respx_httpx(self: OpenAICompatibleClient) -> AsyncOpenAI:
        return AsyncOpenAI(
            base_url=self.base_url,
            api_key=self.secret_val,
            timeout=self.timeout,
            http_client=httpx.AsyncClient(timeout=self.timeout),
        )

    async with get_db_connection(isolated_test_env) as db:
        cfg = await get_decision_config(db)
        assert cfg.api_protocol == "auto"
        assert cfg.effective_protocol == "chat_json"

        with patch.object(OpenAICompatibleClient, "_get_sdk_client", _sdk_with_respx_httpx):
            decision = await decide_turn_routing(db, user_text="明天下午三點提醒我開會")
        assert decision.used_fallback is False
        assert decision.tool_domains == ["schedule"]
        assert chat_route.call_count == 1
        assert sysone_route.call_count == 0

        # Manual override to systemone works via update_decision_config
        updated = await update_decision_config(db, DecisionConfigUpdate(api_protocol="systemone"))
        assert updated.api_protocol == "systemone"
        assert updated.effective_protocol == "systemone"
