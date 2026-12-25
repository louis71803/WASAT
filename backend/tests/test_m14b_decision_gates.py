"""Milestone 14B automated tests: Gate 1/2/3 Decision gates, 5 hard locks, AST matrix, and M14A edge fixes."""

import ast
import asyncio
import json
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from app.agent.attachment_governance import (
    purge_expired_attachments,
    resolve_attachment_disk_path,
    set_attachments_dir_override,
)
from app.agent.attachments import save_uploaded_attachment
from app.agent.history import load_history_messages
from app.agent.loop import run_agent_chat_sync
from app.agent.memory import upsert_profile_fact
from app.agent.schemas import ProfileFactUpsertRequest
from app.agent.tool_definitions import AGENT_TOOLS_SCHEMA
from app.agent.tools import dispatch_agent_tool
from app.core.database import get_db_connection, init_db
from app.finance.schemas import (
    AssetAccountOption,
    CurrencyOption,
    FinanceOptionsResponse,
)
from app.llm.base import LLMResponse, Message, ToolCall
from app.llm.factory import (
    is_role_configured,
    set_llm_client_override,
    set_role_llm_client_override,
)
from app.main import app
from app.notifications.service import create_notification
from app.presence.away_guard import is_in_away_schedule
from app.proactive.context_guard import evaluate_desk_context_guard
from app.proactive.schemas import ProactiveConfigUpdate, ProactiveRuleCreate
from app.proactive.service import create_proactive_rule, update_proactive_config
from app.settings.schemas import AppSettingsUpdate
from app.settings.service import update_settings
from fastapi.testclient import TestClient
from PIL import Image

WASAT_ROOT = Path(__file__).resolve().parents[2]


def _make_jpeg_bytes() -> bytes:
    buf = BytesIO()
    Image.new("RGB", (64, 64), (180, 120, 90)).save(buf, format="JPEG")
    return buf.getvalue()


class _ScriptedChatLLM:
    """Mock chat LLM recording every call's messages/tools and returning scripted responses."""

    def __init__(self, responses: list[LLMResponse]) -> None:
        self.responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    async def chat(
        self,
        messages: Sequence[dict[str, Any] | Message],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        self.calls.append({"messages": list(messages), "tools": tools, "temperature": temperature})
        if self.responses:
            return self.responses.pop(0)
        return LLMResponse(content="OK", model="mock-chat")


class _MockDecisionLLM:
    """Mock decision LLM supporting scripted JSON replies, sleep delays, and strict kwarg signature."""

    def __init__(self, replies: list[str], *, delay_sec: float = 0.0) -> None:
        self.replies = list(replies)
        self.delay_sec = delay_sec
        self.calls: list[dict[str, Any]] = []

    async def chat(
        self,
        messages: Sequence[dict[str, Any] | Message],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
        *,
        max_tokens: int | None = None,
        response_format: dict[str, Any] | None = None,
    ) -> LLMResponse:
        self.calls.append({
            "messages": list(messages),
            "tools": tools,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "response_format": response_format,
        })
        if self.delay_sec > 0:
            await asyncio.sleep(self.delay_sec)
        text = self.replies.pop(0) if self.replies else "{}"
        return LLMResponse(content=text, model="mock-decision")


def _tool_names(tools: list[dict[str, Any]] | None) -> set[str]:
    return {str(t["function"]["name"]) for t in (tools or [])}


@pytest.mark.asyncio
async def test_1_zero_regression_global_override_never_hijacks_decision(isolated_test_env: Path) -> None:
    """Global set_llm_client_override(mock_chat) with unconfigured DB decision MUST NOT invoke decision."""
    await init_db(isolated_test_env)
    mock_chat = _ScriptedChatLLM([LLMResponse(content="嗨，我在喔！")])
    set_llm_client_override(mock_chat)

    async with get_db_connection(isolated_test_env) as db:
        assert await is_role_configured(db, "decision") is False
        resp = await run_agent_chat_sync(db, user_message="今天好累喔", channel="main")
        assert resp.reply == "嗨，我在喔！"
        assert len(mock_chat.calls) == 1
        assert len(mock_chat.calls[0]["tools"] or []) == len(AGENT_TOOLS_SCHEMA)


@pytest.mark.asyncio
async def test_2_gate1_casual_compound_toggles_failopen_and_rest_api(isolated_test_env: Path) -> None:
    """Verify Gate 1 casual token reduction, compound multi-domain, feature toggles, Fail-Open, and REST API."""
    await init_db(isolated_test_env)
    ff_opts = FinanceOptionsResponse(
        accounts=[AssetAccountOption(id="1", name="Cash", currency_code="TWD")],
        currencies=[CurrencyOption(code="TWD", name="TWD", symbol="NT$")],
        categories=["餐飲"],
        tags=["Needs"],
    )

    async with get_db_connection(isolated_test_env) as db:
        # 1) Pure casual chat: 1 tool (save_user_preference), skips Firefly & auto-recall, injects tone_hint
        chat_casual = _ScriptedChatLLM([LLMResponse(content="辛苦了，先深呼吸休息一下吧。")])
        dec_casual = _MockDecisionLLM([
            json.dumps({
                "tool_domains": [],
                "needs_memory_recall": False,
                "user_mood_energy": "tired_low",
                "tone_hint": "先溫柔安慰",
                "target_file_categories": [],
                "confidence": 0.94,
            }, ensure_ascii=False)
        ])
        set_role_llm_client_override("chat", chat_casual)
        set_role_llm_client_override("decision", dec_casual)

        ff_mock = AsyncMock(return_value=ff_opts)
        recall_mock = AsyncMock(return_value="## Recalled Relevant Memories\n- old")
        with (
            patch("app.agent.persona.get_finance_options", ff_mock),
            patch("app.agent.loop.build_auto_recall_block", recall_mock),
        ):
            r_casual = await run_agent_chat_sync(db, user_message="今天加班到現在真的好累", channel="main")

        assert "深呼吸" in r_casual.reply
        assert _tool_names(chat_casual.calls[0]["tools"]) == {"save_user_preference"}
        assert ff_mock.call_count == 0
        assert recall_mock.call_count == 0
        sys_prompt = str(chat_casual.calls[0]["messages"][0]["content"])
        assert "先溫柔安慰" in sys_prompt

        # 2) Compound multi-domain turn: habit + schedule + finance -> all 3 domains + Firefly context
        chat_comp = _ScriptedChatLLM([LLMResponse(content="已幫你安排打卡、時間軸與記帳！")])
        dec_comp = _MockDecisionLLM([
            (
                "<think>compound workout + expense</think>\n```json\n"
                '{"tool_domains": ["habit", "calendar", "accounting"], "needs_memory_recall": false, '
                '"user_mood_energy": "neutral", "tone_hint": "", "target_file_categories": [], "confidence": 0.92}\n```'
            )
        ])
        set_role_llm_client_override("chat", chat_comp)
        set_role_llm_client_override("decision", dec_comp)
        with patch("app.agent.persona.get_finance_options", ff_mock):
            await run_agent_chat_sync(db, user_message="剛練完背1小時，買了一瓶49元蛋白飲", channel="web")

        comp_names = _tool_names(chat_comp.calls[0]["tools"])
        assert {"log_habit", "create_schedule", "propose_transaction", "save_user_preference"}.issubset(comp_names)
        assert "write_diary" not in comp_names
        assert ff_mock.call_count == 1

        # 3) Feature toggles (habits + diary disabled): excluded from Schema AND blocked in Dispatcher
        await update_settings(db, AppSettingsUpdate(feature_habits_enabled=False, feature_diary_enabled=False))
        chat_tog = _ScriptedChatLLM([LLMResponse(content="了解")])
        dec_tog = _MockDecisionLLM([
            json.dumps({"tool_domains": ["habit", "diary"], "needs_memory_recall": False, "confidence": 0.95})
        ])
        set_role_llm_client_override("chat", chat_tog)
        set_role_llm_client_override("decision", dec_tog)
        await run_agent_chat_sync(db, user_message="幫我打卡寫日記", channel="web")
        tog_names = _tool_names(chat_tog.calls[0]["tools"])
        assert "log_habit" not in tog_names and "write_diary" not in tog_names

        hab_err = await dispatch_agent_tool(db, "log_habit", {"habit_name": "健身"})
        dia_err = await dispatch_agent_tool(db, "write_diary", {"content": "test"})
        assert "已停用" in str(hab_err.data.get("error", ""))
        assert "已停用" in str(dia_err.data.get("error", ""))
        await update_settings(db, AppSettingsUpdate(feature_habits_enabled=True, feature_diary_enabled=True))

        # 4) Fail-Open on malformed JSON, low confidence (0.4), and timeout
        for bad_dec in (
            _MockDecisionLLM(["NOT VALID JSON AT ALL"]),
            _MockDecisionLLM([json.dumps({"tool_domains": [], "confidence": 0.40})]),
            _MockDecisionLLM([json.dumps({"tool_domains": [], "confidence": 0.99})], delay_sec=0.2),
        ):
            chat_fb = _ScriptedChatLLM([LLMResponse(content="備援正常回覆")])
            set_role_llm_client_override("chat", chat_fb)
            set_role_llm_client_override("decision", bad_dec)
            timeout_patch = patch("app.decision.service.DECISION_TIMEOUT_SEC", 0.05)
            with timeout_patch:
                fb_resp = await run_agent_chat_sync(db, user_message="隨便聊個天", channel="web")
            assert fb_resp.reply == "備援正常回覆"
            assert len(chat_fb.calls[0]["tools"] or []) == len(AGENT_TOOLS_SCHEMA)

    # 5) REST API /api/v1/decision/{config,recent}
    with TestClient(app) as client:
        g_cfg = client.get("/api/v1/decision/config")
        assert g_cfg.status_code == 200
        assert g_cfg.json()["turn_router_enabled"] is True

        p_cfg = client.put("/api/v1/decision/config", json={"schedule_guard_enabled": False})
        assert p_cfg.status_code == 200
        assert p_cfg.json()["schedule_guard_enabled"] is False

        traces = client.get("/api/v1/decision/recent")
        assert traces.status_code == 200
        assert len(traces.json()) >= 4


@pytest.mark.asyncio
async def test_3_five_active_state_hard_locks_override_empty_decision(
    isolated_test_env: Path, tmp_path: Path
) -> None:
    """Even when Decision returns tool_domains=[], all 5 active state hard locks MUST keep their domains."""
    await init_db(isolated_test_env)
    set_attachments_dir_override(tmp_path / "atts")
    empty_json = json.dumps({"tool_domains": [], "needs_memory_recall": False, "confidence": 0.95})

    try:
        async with get_db_connection(isolated_test_env) as db:
            # Lock 1: pending transaction draft -> finance
            c1 = int((await db.execute("INSERT INTO conversations (title, channel) VALUES ('L1', 'web')")).lastrowid or 1)
            await db.execute(
                "INSERT INTO transaction_drafts (conversation_id, title, amount, currency, tx_type, source_name, tx_date, status) "
                "VALUES (?, '午餐', 120, 'TWD', 'withdrawal', 'Cash', '2026-12-21', 'pending')",
                (c1,),
            )
            await db.commit()
            chat1 = _ScriptedChatLLM([LLMResponse(content="好")])
            set_role_llm_client_override("chat", chat1)
            set_role_llm_client_override("decision", _MockDecisionLLM([empty_json]))
            await run_agent_chat_sync(db, user_message="好確認", conversation_id=c1, channel="web")
            assert "confirm_transaction" in _tool_names(chat1.calls[0]["tools"])

            # Lock 2: unexpired pending forget_plan -> forget
            c2 = int((await db.execute("INSERT INTO conversations (title, channel) VALUES ('L2', 'web')")).lastrowid or 2)
            exp_iso = (datetime.now(UTC) + timedelta(minutes=8)).strftime("%Y-%m-%dT%H:%M:%SZ")
            await db.execute(
                "INSERT INTO forget_plans (plan_token, topic_hash, keyword_hashes_json, target_payload_json, scope_summary, status, expires_at, created_at) "
                "VALUES ('tok-lock-2', 'h1', '[]', '{}', '將撤銷 1 筆事實', 'pending', ?, ?)",
                (exp_iso, datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")),
            )
            await db.commit()
            chat2 = _ScriptedChatLLM([LLMResponse(content="收到")])
            set_role_llm_client_override("chat", chat2)
            set_role_llm_client_override("decision", _MockDecisionLLM([empty_json]))
            await run_agent_chat_sync(db, user_message="確定", conversation_id=c2, channel="web")
            assert "execute_forget_plan" in _tool_names(chat2.calls[0]["tools"])

            # Lock 3: pending notification within 6h -> notification
            c3 = int((await db.execute("INSERT INTO conversations (title, channel) VALUES ('L3', 'web')")).lastrowid or 3)
            await create_notification(db, "proactive", "喝水提醒", "記得喝水！")
            chat3 = _ScriptedChatLLM([LLMResponse(content="很棒")])
            set_role_llm_client_override("chat", chat3)
            set_role_llm_client_override("decision", _MockDecisionLLM([empty_json]))
            await run_agent_chat_sync(db, user_message="剛喝完了", conversation_id=c3, channel="web")
            assert "acknowledge_notification" in _tool_names(chat3.calls[0]["tools"])

            # Lock 4: previous turn called list_schedules -> sticky schedule domain
            c4 = int((await db.execute("INSERT INTO conversations (title, channel) VALUES ('L4', 'web')")).lastrowid or 4)
            await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', '查行程')", (c4,))
            await db.execute(
                "INSERT INTO messages (conversation_id, role, content, tool_calls_json) VALUES (?, 'assistant', '', ?)",
                (c4, json.dumps([{"id": "tc1", "type": "function", "function": {"name": "list_schedules", "arguments": "{}"}}])),
            )
            await db.execute(
                "INSERT INTO messages (conversation_id, role, content, tool_calls_json) VALUES (?, 'tool', '{\"items\":[]}', ?)",
                (c4, json.dumps({"tool_call_id": "tc1", "name": "list_schedules"})),
            )
            await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (?, 'assistant', '目前有兩個行程')", (c4,))
            await db.commit()
            chat4 = _ScriptedChatLLM([LLMResponse(content="已修改")])
            set_role_llm_client_override("chat", chat4)
            set_role_llm_client_override("decision", _MockDecisionLLM([empty_json]))
            await run_agent_chat_sync(db, user_message="把第二個刪掉", conversation_id=c4, channel="web")
            assert "delete_schedule" in _tool_names(chat4.calls[0]["tools"])

            # Lock 5: receipt_invoice attachment -> attachment + finance
            c5 = int((await db.execute("INSERT INTO conversations (title, channel) VALUES ('L5', 'web')")).lastrowid or 5)
            att = await save_uploaded_attachment(
                db, filename="receipt.jpg", raw_bytes=_make_jpeg_bytes(), content_type="image/jpeg"
            )
            await db.execute("UPDATE app_settings SET value = 'vision-other' WHERE key = 'role_vision_model'")
            await db.execute(
                "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('role_vision_model', 'vision-other', 0)"
            )
            await db.commit()
            vision_mock = _ScriptedChatLLM([LLMResponse(content="[CATEGORY: receipt_invoice]\n咖啡 85 TWD")])
            chat5 = _ScriptedChatLLM([LLMResponse(content="看到發票囉")])
            set_role_llm_client_override("vision", vision_mock)
            set_role_llm_client_override("chat", chat5)
            set_role_llm_client_override("decision", _MockDecisionLLM([empty_json]))
            await run_agent_chat_sync(db, user_message="", conversation_id=c5, channel="web", attachment_ids=[att.id])
            names5 = _tool_names(chat5.calls[0]["tools"])
            assert {"pin_attachment", "list_attachments", "propose_transaction"}.issubset(names5)
    finally:
        set_attachments_dir_override(None)


@pytest.mark.asyncio
async def test_4_gate2_same_turn_hard_block_and_decision_consent_threshold(isolated_test_env: Path) -> None:
    """Verify Gate 2 blocks same-turn forget execution, blocks ambiguous replies (<0.90), and allows explicit >=0.90."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        await upsert_profile_fact(
            db, ProfileFactUpsertRequest(category="misc", fact_key="secret_proj", fact_value="代號赤壁")
        )
        conv_id = int((await db.execute("INSERT INTO conversations (title, channel) VALUES ('Forget', 'web')")).lastrowid or 1)
        await db.commit()

        # 1) Same-turn plan_forget_memory -> execute_forget_plan MUST be hard-blocked before DB deletion
        # Capture plan_token dynamically in step 2
        plan_step_resp = LLMResponse(
            content="",
            tool_calls=[ToolCall(id="c1", name="plan_forget_memory", arguments_json=json.dumps({"topic": "赤壁"}))],
        )
        set_role_llm_client_override("decision", _MockDecisionLLM([
            json.dumps({"tool_domains": ["forget"], "needs_memory_recall": False, "confidence": 0.95})
        ]))

        class _SameTurnSneakyLLM:
            def __init__(self) -> None:
                self.step = 0

            async def chat(self, messages: Sequence[dict[str, Any] | Message], tools: Any = None, temperature: float = 0.7) -> LLMResponse:
                self.step += 1
                if self.step == 1:
                    return plan_step_resp
                if self.step == 2:
                    tool_body = json.loads(str(messages[-1]["content"]))  # type: ignore[index]
                    return LLMResponse(
                        content="",
                        tool_calls=[ToolCall(
                            id="c2",
                            name="execute_forget_plan",
                            arguments_json=json.dumps({"plan_token": tool_body["plan_token"], "user_explicitly_confirmed": True}),
                        )],
                    )
                return LLMResponse(content="請確認是否要永久遺忘。")

        set_role_llm_client_override("chat", _SameTurnSneakyLLM())
        r_same = await run_agent_chat_sync(db, user_message="忘掉赤壁", conversation_id=conv_id, channel="web")
        assert len(r_same.tool_cards) == 2
        assert r_same.tool_cards[1].result["status"] == "rejected_same_turn"
        plan_token = r_same.tool_cards[0].result["plan_token"]
        row_after_same = await (await db.execute("SELECT status FROM forget_plans WHERE plan_token = ?", (plan_token,))).fetchone()
        assert row_after_same is not None and str(row_after_same["status"]) == "pending"

        # 2) Next turn ambiguous reply ("好像可以吧") -> Decision confidence 0.65 -> rejected_by_decision_guard, token stays pending
        exec_tc = LLMResponse(
            content="",
            tool_calls=[ToolCall(
                id="c3",
                name="execute_forget_plan",
                arguments_json=json.dumps({"plan_token": plan_token, "user_explicitly_confirmed": True}),
            )],
        )
        set_role_llm_client_override("chat", _ScriptedChatLLM([exec_tc, LLMResponse(content="請再明確確認一次喔。")]))
        set_role_llm_client_override("decision", _MockDecisionLLM([
            json.dumps({"tool_domains": ["forget"], "needs_memory_recall": False, "confidence": 0.92}),
            json.dumps({"is_unambiguous_consent": False, "confidence": 0.65, "reason": "語氣猶豫"}),
        ]))
        r_amb = await run_agent_chat_sync(db, user_message="好像可以吧", conversation_id=conv_id, channel="web")
        assert r_amb.tool_cards[0].result["status"] == "rejected_by_decision_guard"
        row_after_amb = await (await db.execute("SELECT status FROM forget_plans WHERE plan_token = ?", (plan_token,))).fetchone()
        assert row_after_amb is not None and str(row_after_amb["status"]) == "pending"

        # 3) Explicit consent ("我確定要永久忘記") -> Decision true + 0.96 -> executes cleanly
        exec_tc2 = LLMResponse(
            content="",
            tool_calls=[ToolCall(
                id="c4",
                name="execute_forget_plan",
                arguments_json=json.dumps({"plan_token": plan_token, "user_explicitly_confirmed": True}),
            )],
        )
        set_role_llm_client_override("chat", _ScriptedChatLLM([exec_tc2, LLMResponse(content="已完成安全遺忘與檢索驗證。")]))
        set_role_llm_client_override("decision", _MockDecisionLLM([
            json.dumps({"tool_domains": ["forget"], "needs_memory_recall": False, "confidence": 0.96}),
            json.dumps({"is_unambiguous_consent": True, "confidence": 0.96, "reason": "明確完整確認"}),
        ]))
        r_ok = await run_agent_chat_sync(db, user_message="我確定要永久忘記", conversation_id=conv_id, channel="web")
        assert r_ok.tool_cards[0].result["status"] == "completed"
        assert r_ok.tool_cards[0].result["cleaned_verified"] is True


@pytest.mark.asyncio
async def test_5_gate3_semantic_schedule_guard_and_zero_blocking_cache(isolated_test_env: Path) -> None:
    """Unknown schedule calls Decision once, caches verdict for proactive & presence; L1 blacklist uses 0 calls."""
    await init_db(isolated_test_env)
    fixed_utc = datetime(2026, 12, 21, 7, 0, 0, tzinfo=UTC)  # 15:00 Asia/Taipei

    async with get_db_connection(isolated_test_env) as db:
        await update_proactive_config(
            db, ProactiveConfigUpdate(proactive_enabled=True, desk_whitelist_keywords="寫程式")
        )
        rule = await create_proactive_rule(
            db,
            ProactiveRuleCreate(
                name="桌前喝水", rule_type="hydration", trigger_type="interval", interval_minutes=60, enabled=True, desk_only=True
            ),
        )
        await db.execute(
            "INSERT INTO schedule_items (kind, title, description, start_at, end_at, status) "
            "VALUES ('schedule', '去實驗室報 paper', '準備簡報與文獻', '2026-12-21T14:00:00+08:00', '2026-12-21T16:30:00+08:00', 'pending')"
        )
        await db.commit()

        dec_mock = _MockDecisionLLM([
            json.dumps({"is_desk_work": True, "confidence": 0.88, "reason": "報 paper 與準備簡報多在電腦前"})
        ])
        set_role_llm_client_override("decision", dec_mock)

        allowed1, reason1 = await evaluate_desk_context_guard(db, rule, now_utc=fixed_utc)
        assert allowed1 is True and reason1 is None
        assert len(dec_mock.calls) == 1

        # Second check & presence/away_guard MUST hit schedule_verdict_cache with ZERO extra Decision calls
        allowed2, _ = await evaluate_desk_context_guard(db, rule, now_utc=fixed_utc)
        away_flag = await is_in_away_schedule(db, now_utc=fixed_utc)
        assert allowed2 is True
        assert away_flag is False
        assert len(dec_mock.calls) == 1

        # L1 away_schedule_keywords overrides everything with ZERO Decision calls
        await upsert_profile_fact(
            db, ProfileFactUpsertRequest(category="proactive", fact_key="away_schedule_keywords", fact_value="實驗室")
        )
        allowed3, reason3 = await evaluate_desk_context_guard(db, rule, now_utc=fixed_utc)
        assert allowed3 is False and reason3 == "busy_in_schedule: 去實驗室報 paper"
        assert len(dec_mock.calls) == 1


@pytest.mark.asyncio
async def test_6_ast_dependency_boundaries_and_m14a_edge_fixes(
    isolated_test_env: Path, tmp_path: Path
) -> None:
    """Verify AST dependency matrix for presence/decision/agent and M14A history/orphan fixes."""
    def _imports_in_dir(directory: Path) -> set[str]:
        found: set[str] = set()
        for py_file in directory.rglob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    found.update(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    found.add(node.module)
        return found

    app_dir = WASAT_ROOT / "backend" / "app"
    presence_imports = _imports_in_dir(app_dir / "presence")
    decision_imports = _imports_in_dir(app_dir / "decision")
    agent_imports = _imports_in_dir(app_dir / "agent")

    assert not any(i.startswith(("app.decision", "app.llm", "app.agent", "app.proactive")) for i in presence_imports)
    allowed_decision_prefixes = ("app.core", "app.llm", "app.decision")
    for imp in decision_imports:
        if imp.startswith("app."):
            assert imp.startswith(allowed_decision_prefixes), f"Forbidden import in decision/: {imp}"
    assert not any(i.startswith("app.memory_consolidation") for i in agent_imports)

    # M14A edge fixes: history attachment tag, list_attachments orphan filter, >24h orphan purge
    await init_db(isolated_test_env)
    set_attachments_dir_override(tmp_path / "atts_edge")
    try:
        async with get_db_connection(isolated_test_env) as db:
            cid = int((await db.execute("INSERT INTO conversations (title, channel) VALUES ('AttHist', 'main')")).lastrowid or 1)
            mid = int((await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', '')", (cid,))).lastrowid or 1)
            await db.commit()

            bound = await save_uploaded_attachment(
                db, filename="invoice_01.jpg", raw_bytes=_make_jpeg_bytes(), content_type="image/jpeg", conversation_id=cid
            )
            await db.execute(
                "UPDATE message_attachments SET message_id = ?, file_category = 'receipt_invoice', extracted_text = '拉麵 280 TWD' WHERE id = ?",
                (mid, bound.id),
            )
            orphan_old = await save_uploaded_attachment(
                db,
                filename="abandoned.jpg",
                raw_bytes=_make_jpeg_bytes(),
                content_type="image/jpeg",
                now_utc=datetime.now(UTC) - timedelta(hours=30),
            )
            await db.commit()

            # history.py attaches [隨附檔案 #id: ...] marker to image-only user turn
            hist = await load_history_messages(db, cid)
            assert len(hist) == 1
            assert f"[隨附檔案 #{bound.id}: invoice_01.jpg | 分類: receipt_invoice | 摘錄: 拉麵 280 TWD]" in hist[0]["content"]

            # list_attachments Agent tool excludes unbound orphan pre-uploads
            listed = await dispatch_agent_tool(db, "list_attachments", {"limit": 10})
            listed_ids = [a["id"] for a in listed.data["attachments"]]
            assert bound.id in listed_ids
            assert orphan_old.id not in listed_ids

            # purge_expired_attachments removes >24h abandoned orphan file + DB row
            orphan_disk = resolve_attachment_disk_path(orphan_old.storage_path)
            assert orphan_disk.exists()
            purge_res = await purge_expired_attachments(db)
            assert purge_res["purged_count"] == 1
            assert not orphan_disk.exists()
            row_gone = await (await db.execute("SELECT id FROM message_attachments WHERE id = ?", (orphan_old.id,))).fetchone()
            assert row_gone is None
    finally:
        set_attachments_dir_override(None)
