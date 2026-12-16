"""Tests for Dual-Track LLM, Timezone System Prompt, L1/FTS5/LIKE Memory, and HITL Agent Loop."""

import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from app.agent.persona import build_system_prompt
from app.core.database import get_db_connection, init_db
from app.llm.base import LLMChunk, LLMResponse, ToolCall
from app.llm.factory import set_llm_client_override
from app.llm.litellm_client import LiteLLMClient
from app.main import app
from fastapi.testclient import TestClient


class ScriptedMockLLM:
    """Deterministic scripted LLMClient for testing multi-step tool calling & max_steps."""

    def __init__(self, responses: list[LLMResponse]) -> None:
        self.responses = list(responses)
        self.calls: list[list[dict[str, Any]]] = []

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        self.calls.append(messages)
        if self.responses:
            return self.responses.pop(0)
        return LLMResponse(content="預設回覆", tool_calls=[], model="mock-model")

    async def stream_chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[LLMChunk]:
        resp = await self.chat(messages, tools=tools, temperature=temperature)
        yield LLMChunk(delta_text=resp.content, tool_calls=resp.tool_calls, finish_reason="stop")

    async def test_connection(self) -> tuple[bool, str]:
        return True, "Mock LLM connected"


@pytest.mark.asyncio
async def test_litellm_graceful_degradation_when_uninstalled(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify LiteLLMClient degrades gracefully without crashing startup when litellm is missing."""
    import importlib

    real_import = importlib.import_module

    def fake_import(name: str, package: str | None = None) -> Any:
        if name == "litellm":
            raise ImportError("No module named 'litellm'")
        return real_import(name, package)

    monkeypatch.setattr(importlib, "import_module", fake_import)
    client = LiteLLMClient(model="gpt-4o-mini", api_key="sk-test")
    ok, msg = await client.test_connection()
    assert ok is False
    assert "requirements-optional.txt" in msg


@pytest.mark.asyncio
async def test_cross_timezone_system_prompt_injection(isolated_test_env: Path) -> None:
    """Verify System Prompt injects exact timezone-aware local datetime and UTC offset."""
    await init_db(isolated_test_env)
    fixed_utc = datetime(2026, 12, 11, 3, 5, 0, tzinfo=UTC)

    async with get_db_connection(isolated_test_env) as db:
        # 1. Test Asia/Taipei (UTC+08:00 -> 11:05:00)
        await db.execute(
            """
            INSERT INTO app_settings (key, value, is_secret)
            VALUES ('user_name', 'Alex', 0), ('bot_name', 'WASAT-Bot', 0), ('timezone', 'Asia/Taipei', 0)
            """
        )
        await db.commit()
        prompt_tw = await build_system_prompt(db, now_utc=fixed_utc)
        assert "Alex" in prompt_tw
        assert "WASAT-Bot" in prompt_tw
        assert "2026-12-11T11:05:00+08:00" in prompt_tw
        assert "Asia/Taipei (UTC+08:00)" in prompt_tw
        assert "propose_transaction" in prompt_tw

        # 2. Switch to Europe/Dublin (Winter UTC+00:00 -> 03:05:00)
        await db.execute("UPDATE app_settings SET value = 'Europe/Dublin' WHERE key = 'timezone'")
        await db.commit()
        prompt_ie = await build_system_prompt(db, now_utc=fixed_utc)
        assert "2026-12-11T03:05:00+00:00" in prompt_ie
        assert "Europe/Dublin" in prompt_ie


def test_memory_profile_history_and_short_cjk_search(isolated_test_env: Path) -> None:
    """Verify L1 profile previous_value tracking and 1-2 char CJK ('拉麵') + long FTS5 search."""
    mock_llm = ScriptedMockLLM([LLMResponse(content="好的，已記下您今天晚餐吃了豚骨拉麵！")])
    set_llm_client_override(mock_llm)

    with TestClient(app) as client:
        # 1. Upsert L1 profile fact twice to verify previous_value retention
        first = client.post(
            "/api/v1/agent/memory/profile",
            json={"category": "finance", "fact_key": "default_account", "fact_value": "CTBC Cash (TWD)"},
        ).json()
        assert first["previous_value"] is None

        second = client.post(
            "/api/v1/agent/memory/profile",
            json={"category": "finance", "fact_key": "default_account", "fact_value": "Revolut (EUR)"},
        ).json()
        assert second["fact_value"] == "Revolut (EUR)"
        assert second["previous_value"] == "CTBC Cash (TWD)"

        # 2. Create a conversation message containing Chinese text
        chat_resp = client.post(
            "/api/v1/agent/chat",
            json={"message": "我今天晚餐在台北吃了超濃郁的豚骨拉麵花了 280 元", "stream": False},
        )
        assert chat_resp.status_code == 200

        # 3. Search 2-char CJK query '拉麵' (triggers LIKE fallback on trigram table)
        short_hits = client.get("/api/v1/agent/memory/search?q=拉麵").json()
        assert len(short_hits) >= 1
        assert any("豚骨拉麵" in h["content"] for h in short_hits)

        # 4. Search >=3 char query '超濃郁的豚骨拉麵' (uses FTS5 trigram MATCH)
        long_hits = client.get("/api/v1/agent/memory/search?q=超濃郁的豚骨拉麵").json()
        assert len(long_hits) >= 1
        assert any("280" in h["content"] for h in long_hits)


@respx.mock
def test_agent_two_phase_hitl_transaction_flow_and_sse() -> None:
    """Verify Agent calls get_finance_options -> propose_transaction (no direct Firefly write) -> confirm."""
    mock_url = "http://mock-firefly.local:18080"
    respx.get(f"{mock_url}/api/v1/accounts").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {
                        "id": "1",
                        "attributes": {
                            "name": "Revolut EUR",
                            "currency_code": "EUR",
                            "currency_symbol": "€",
                            "current_balance": "500.00",
                            "active": True,
                        },
                    }
                ]
            },
        )
    )
    respx.get(f"{mock_url}/api/v1/currencies").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"id": "1", "attributes": {"code": "EUR", "name": "Euro", "symbol": "€", "enabled": True}}]},
        )
    )
    respx.get(f"{mock_url}/api/v1/categories").mock(
        return_value=httpx.Response(200, json={"data": [{"id": "1", "attributes": {"name": "餐飲"}}]})
    )
    respx.get(f"{mock_url}/api/v1/tags").mock(
        return_value=httpx.Response(200, json={"data": [], "meta": {"pagination": {"total_pages": 1}}})
    )
    ff_post = respx.post(f"{mock_url}/api/v1/transactions").mock(
        return_value=httpx.Response(200, json={"data": {"id": "888", "attributes": {}}})
    )
    respx.get(f"{mock_url}/api/v1/transactions").mock(
        return_value=httpx.Response(200, json={"data": []})
    )
    respx.get(f"{mock_url}/api/v1/available-budgets").mock(
        return_value=httpx.Response(200, json={"data": []})
    )

    # Turn 1 scripted LLM: 1) call get_finance_options, 2) call propose_transaction, 3) ask user
    turn1_llm = ScriptedMockLLM(
        [
            LLMResponse(
                tool_calls=[
                    ToolCall(id="call_1", name="get_finance_options", arguments_json="{}"),
                ]
            ),
            LLMResponse(
                tool_calls=[
                    ToolCall(
                        id="call_2",
                        name="propose_transaction",
                        arguments_json=json.dumps(
                            {
                                "title": "Dublin Lunch",
                                "amount": 15.5,
                                "currency": "EUR",
                                "source_name": "Revolut EUR",
                                "category": "餐飲",
                            }
                        ),
                    )
                ]
            ),
            LLMResponse(content="已為您建立待確認記帳草稿（15.5 EUR，Revolut EUR），請確認是否入帳？"),
        ]
    )
    set_llm_client_override(turn1_llm)

    with TestClient(app) as client:
        client.put(
            "/api/v1/settings",
            json={"firefly_base_url": mock_url, "firefly_api_token": "mock-pat-123456"},
        )

        # Execute Turn 1 via SSE stream
        sse_resp = client.post(
            "/api/v1/agent/chat",
            json={"message": "幫我記帳午餐 15.5 歐元", "stream": True},
        )
        assert sse_resp.status_code == 200
        raw_sse = sse_resp.text
        assert "event: tool_call" in raw_sse
        assert "event: transaction_draft" in raw_sse
        assert "Dublin Lunch" in raw_sse
        # Verify Firefly POST was NOT called during Turn 1 proposal!
        assert ff_post.call_count == 0

        # Check pending draft exists
        drafts = client.get("/api/v1/finance/drafts?status=pending").json()
        assert len(drafts) == 1
        draft_id = drafts[0]["id"]

        # Turn 2: User confirms via Agent
        turn2_llm = ScriptedMockLLM(
            [
                LLMResponse(
                    tool_calls=[
                        ToolCall(
                            id="call_3",
                            name="confirm_transaction",
                            arguments_json=json.dumps({"draft_id": draft_id}),
                        )
                    ]
                ),
                LLMResponse(content="已確認並成功寫入 Firefly III！"),
            ]
        )
        set_llm_client_override(turn2_llm)
        turn2_resp = client.post(
            "/api/v1/agent/chat",
            json={"message": "確認入帳", "stream": False},
        )
        assert turn2_resp.status_code == 200
        assert ff_post.call_count == 1


def test_agent_loop_max_steps_guard() -> None:
    """Verify Agent loop terminates safely at max_steps=6 even if LLM endlessly calls tools."""
    infinite_tool_calls = [
        LLMResponse(
            tool_calls=[
                ToolCall(id=f"loop_{i}", name="list_schedules", arguments_json="{}")
            ]
        )
        for i in range(10)
    ]
    set_llm_client_override(ScriptedMockLLM(infinite_tool_calls))

    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/agent/chat",
            json={"message": "測試無限工具迴圈保護", "stream": False},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["steps_used"] == 6
        assert "max_steps=6" in body["reply"]


@respx.mock
def test_agent_save_user_preference_and_system_prompt_firefly_context() -> None:
    """Verify save_user_preference tool updates L1 profile with history and prompt injects Firefly accounts."""
    mock_url = "http://mock-firefly.local:18080"
    respx.get(f"{mock_url}/api/v1/accounts").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {"id": "1", "attributes": {"name": "現金皮夾", "currency_code": "TWD", "active": True}},
                ]
            },
        )
    )
    respx.get(f"{mock_url}/api/v1/currencies").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"id": "1", "attributes": {"code": "TWD", "name": "TWD", "symbol": "NT$", "enabled": True}}]},
        )
    )
    respx.get(f"{mock_url}/api/v1/categories").mock(
        return_value=httpx.Response(200, json={"data": []})
    )
    respx.get(f"{mock_url}/api/v1/tags").mock(
        return_value=httpx.Response(200, json={"data": [], "meta": {"pagination": {"total_pages": 1}}})
    )

    pref_llm = ScriptedMockLLM(
        [
            LLMResponse(
                tool_calls=[
                    ToolCall(
                        id="pref_1",
                        name="save_user_preference",
                        arguments_json=json.dumps(
                            {
                                "category": "finance",
                                "fact_key": "default_cash_account",
                                "fact_value": "現金皮夾 (TWD)",
                            }
                        ),
                    )
                ]
            ),
            LLMResponse(content="好的，已為您記住日常預設使用「現金皮夾 (TWD)」。"),
        ]
    )
    set_llm_client_override(pref_llm)

    with TestClient(app) as client:
        client.put(
            "/api/v1/settings",
            json={"firefly_base_url": mock_url, "firefly_api_token": "mock-pat-123456"},
        )
        resp = client.post(
            "/api/v1/agent/chat",
            json={"message": "記住我平常記帳都用現金皮夾", "stream": False},
        )
        assert resp.status_code == 200
        assert "現金皮夾" in resp.json()["reply"]

        # Verify System Prompt sent to LLM included the live Firefly accounts snapshot
        sys_msg = pref_llm.calls[0][0]["content"]
        assert '"現金皮夾" [currency: TWD]' in sys_msg
        assert "match the user's input language" in sys_msg.lower()

        # Verify L1 profile fact persisted
        facts = client.get("/api/v1/agent/memory/profile").json()
        assert any(f["fact_key"] == "default_cash_account" and f["fact_value"] == "現金皮夾 (TWD)" for f in facts)


def test_conversation_archive_and_delete_preserves_l1_profile(isolated_test_env: Path) -> None:
    """Verify conversation hiding (is_archived) and deleting conversation preserves L1 profile facts."""
    mock_llm = ScriptedMockLLM([LLMResponse(content="收到，已建立測試會話！")])
    set_llm_client_override(mock_llm)

    with TestClient(app) as client:
        # 1. Create a conversation
        chat_res = client.post(
            "/api/v1/agent/chat",
            json={"message": "測試隱藏與刪除會話", "stream": False},
        ).json()
        conv_id = chat_res["conversation_id"]
        detail = client.get(f"/api/v1/agent/conversations/{conv_id}").json()
        first_msg_id = detail["messages"][0]["id"]

        # 2. Link an L1 profile fact to a message inside this conversation
        fact_res = client.post(
            "/api/v1/agent/memory/profile",
            json={
                "category": "naming",
                "fact_key": "title_format",
                "fact_value": "商店:品項",
                "source_message_id": first_msg_id,
            },
        ).json()
        assert fact_res["source_message_id"] == first_msg_id

        # 3. Archive conversation -> excluded from default list, present with include_archived=true
        patch_res = client.patch(
            f"/api/v1/agent/conversations/{conv_id}",
            json={"is_archived": True, "title": "已封存會話"},
        ).json()
        assert patch_res["is_archived"] is True
        assert patch_res["title"] == "已封存會話"

        active_list = client.get("/api/v1/agent/conversations").json()
        assert all(c["id"] != conv_id for c in active_list)

        all_list = client.get("/api/v1/agent/conversations?include_archived=true").json()
        assert any(c["id"] == conv_id and c["is_archived"] is True for c in all_list)

        # 4. Delete conversation -> L1 fact must remain intact with source_message_id set to None
        del_res = client.delete(f"/api/v1/agent/conversations/{conv_id}")
        assert del_res.status_code == 204
        assert client.get(f"/api/v1/agent/conversations/{conv_id}").status_code == 404

        facts = client.get("/api/v1/agent/memory/profile").json()
        preserved = next((f for f in facts if f["fact_key"] == "title_format"), None)
        assert preserved is not None
        assert preserved["fact_value"] == "商店:品項"
        assert preserved["source_message_id"] is None

