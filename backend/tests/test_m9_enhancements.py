"""Tests for Milestone 9.1: multi-draft collecting, conversation isolation, currency inheritance, create_habit tool with end_date, and /help command."""

import json
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from app.agent.loop import run_agent_chat_sync
from app.channels.discord.commands import (
    check_interaction_allowed,
)
from app.channels.discord.config import (
    update_discord_config,
)
from app.channels.discord.schemas import DiscordConfigUpdate
from app.channels.discord.views import (
    build_draft_embed,
    build_help_embed,
    create_draft_confirm_view,
)
from app.core.database import get_db_connection, init_db
from app.finance.schemas import (
    AssetAccountOption,
    CurrencyOption,
    FinanceOptionsResponse,
    TransactionDraftCreateRequest,
)
from app.llm.base import LLMResponse, ToolCall
from app.llm.factory import set_llm_client_override
from app.main import app
from fastapi.testclient import TestClient


class DummyScriptedLLM:
    """Mock LLM returning scripted tool call responses."""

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
        return LLMResponse(content="處理完成！", tool_calls=[], model="mock")

    async def test_connection(self) -> tuple[bool, str]:
        return True, "OK"


class DummyDiscordModule:
    class Embed:
        def __init__(self, title: str = "", description: str = "", color: int = 0) -> None:
            self.title = title
            self.description = description
            self.color = color
            self.fields: list[dict[str, Any]] = []
            self.footer: str = ""

        def add_field(self, *, name: str, value: str, inline: bool = False) -> None:
            self.fields.append({"name": name, "value": value, "inline": inline})

        def set_footer(self, *, text: str) -> None:
            self.footer = text

    class ButtonStyle:
        success = "success"
        secondary = "secondary"

    class ui:
        class View:
            def __init__(self, timeout: int = 3600) -> None:
                self.timeout = timeout
                self.children: list[Any] = []

            def add_item(self, item: Any) -> None:
                self.children.append(item)

        class Button:
            def __init__(
                self,
                label: str = "",
                style: str = "secondary",
                disabled: bool = False,
            ) -> None:
                self.label = label
                self.style = style
                self.disabled = disabled
                self.callback = None


@pytest.mark.asyncio
async def test_single_turn_multi_draft_collection(isolated_test_env: Path) -> None:
    """Verify run_agent_chat_sync collects ALL transaction drafts when multiple propose_transaction calls fire."""
    await init_db(isolated_test_env)
    scripted_llm = DummyScriptedLLM(
        [
            LLMResponse(
                content="好的，幫您記這兩筆帳",
                tool_calls=[
                    ToolCall(
                        id="c1",
                        name="propose_transaction",
                        arguments_json=json.dumps({"title": "便當", "amount": 110, "currency": "TWD"}),
                    ),
                    ToolCall(
                        id="c2",
                        name="propose_transaction",
                        arguments_json=json.dumps({"title": "咖啡", "amount": 65, "currency": "TWD"}),
                    ),
                ],
            ),
            LLMResponse(content="已為您產生 2 筆待確認草稿，請點擊卡片確認。", tool_calls=[]),
        ]
    )
    set_llm_client_override(scripted_llm)

    async with get_db_connection(isolated_test_env) as db:
        chat_resp = await run_agent_chat_sync(
            db,
            user_message="午餐排骨便當110元、午後買美式咖啡65元",
            channel="web",
        )
        assert len(chat_resp.transaction_drafts) == 2
        titles = {d["title"] for d in chat_resp.transaction_drafts}
        assert titles == {"便當", "咖啡"}


@pytest.mark.asyncio
async def test_draft_currency_inheritance_from_firefly_account(isolated_test_env: Path) -> None:
    """Verify empty currency inherits the exact currency_code of the matched asset account."""
    await init_db(isolated_test_env)
    mock_opts = FinanceOptionsResponse(
        default_currency="TWD",
        accounts=[
            AssetAccountOption(
                id="1",
                name="Revolut Vault",
                currency_code="EUR",
                currency_symbol="€",
                current_balance=250.0,
            ),
            AssetAccountOption(
                id="2",
                name="Sandbox Cash",
                currency_code="USD",
                currency_symbol="$",
                current_balance=100.0,
            ),
        ],
        currencies=[
            CurrencyOption(code="EUR", name="Euro", symbol="€"),
            CurrencyOption(code="USD", name="US Dollar", symbol="$"),
        ],
        categories=["餐飲"],
        tags=[],
    )

    with patch("app.finance.drafts.get_finance_options", AsyncMock(return_value=mock_opts)):
        from app.finance.drafts import create_transaction_draft

        async with get_db_connection(isolated_test_env) as db:
            # 1. Source matches Revolut Vault -> inherits EUR
            d1 = await create_transaction_draft(
                db,
                TransactionDraftCreateRequest(
                    title="歐洲午餐",
                    amount=18.5,
                    currency="",  # empty requested
                    source_name="Revolut Vault",
                ),
            )
            assert d1.currency == "EUR"

            # 2. Source matches Sandbox Cash, currency requested is TWD (which is not in valid currencies) -> inherits USD
            d2 = await create_transaction_draft(
                db,
                TransactionDraftCreateRequest(
                    title="美金咖啡",
                    amount=5.0,
                    currency="TWD",
                    source_name="Sandbox Cash",
                ),
            )
            assert d2.currency == "USD"


def test_draft_conversation_id_filtering(isolated_test_env: Path) -> None:
    """Verify GET /api/v1/finance/drafts?conversation_id= only returns drafts for that conversation."""
    with TestClient(app) as client:
        # Create conversations first to satisfy foreign key constraint
        c1 = client.post("/api/v1/agent/chat", json={"message": "hello c1", "stream": False}).json()
        conv1_id = c1["conversation_id"]
        c2 = client.post("/api/v1/agent/chat", json={"message": "hello c2", "stream": False}).json()
        conv2_id = c2["conversation_id"]

        # Create draft for conversation 1
        d1 = client.post(
            "/api/v1/finance/drafts",
            json={"title": "對話1的午餐", "amount": 100, "conversation_id": conv1_id},
        ).json()

        # Create draft for conversation 2
        d2 = client.post(
            "/api/v1/finance/drafts",
            json={"title": "對話2的咖啡", "amount": 60, "conversation_id": conv2_id},
        ).json()

        # Query conversation 1
        res1 = client.get(f"/api/v1/finance/drafts?conversation_id={conv1_id}").json()
        assert len(res1) == 1
        assert res1[0]["id"] == d1["id"]

        # Query conversation 2
        res2 = client.get(f"/api/v1/finance/drafts?conversation_id={conv2_id}").json()
        assert len(res2) == 1
        assert res2[0]["id"] == d2["id"]

        # Query non-existent conversation
        assert client.get("/api/v1/finance/drafts?conversation_id=9999").json() == []


@pytest.mark.asyncio
async def test_create_habit_tool_with_end_date_and_duplicate_guard(isolated_test_env: Path) -> None:
    """Verify create_habit Agent tool persists end_date and gracefully handles existing habits."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        from app.agent.habit_tools import execute_create_habit

        res = await execute_create_habit(
            db,
            name="每日閱讀《說理》50頁",
            target_per_day=50,
            unit="頁",
            icon="📖",
            color="#3B82F6",
            end_date="2026-11-21",
        )
        assert res["status"] == "created"
        assert res["habit"]["name"] == "每日閱讀《說理》50頁"
        assert res["habit"]["end_date"] == "2026-11-21"
        assert res["habit"]["target_per_day"] == 50

        # Duplicate attempt -> status "exists", no crash
        dup_res = await execute_create_habit(
            db,
            name="每日閱讀《說理》50頁",
        )
        assert dup_res["status"] == "exists"
        assert "已存在" in dup_res["message"]


def test_discord_views_and_help_command(isolated_test_env: Path) -> None:
    """Verify build_help_embed, warning locks on DraftConfirmView, and /help allowlist check."""
    with patch("app.channels.discord.views._load_discord", return_value=DummyDiscordModule):
        help_embed = build_help_embed()
        assert "使用指南" in help_embed.title
        assert any("/summary" in f["value"] for f in help_embed.fields)
        assert any("自然語言" in f["name"] for f in help_embed.fields)

        # Draft with warnings locks confirm button from the start
        draft_dict = {
            "id": 1,
            "title": "測試警告",
            "amount": 100,
            "currency": "TWD",
            "status": "pending",
            "is_valid": False,
            "validation_warnings": ["幣別未啟用"],
        }
        draft_embed = build_draft_embed(draft_dict)
        assert "白名單校驗未通過" in draft_embed.title

        # Test Discord View confirm button is disabled when locked
        view = create_draft_confirm_view(draft_dict)
        assert view.confirm_btn.disabled is True


@pytest.mark.asyncio
async def test_discord_help_slash_command_allowlist_guard(isolated_test_env: Path) -> None:
    """Verify /help slash command requires user to be in Allowed User ID allowlist."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        await update_discord_config(
            db,
            DiscordConfigUpdate(allowed_user_id="888999"),
        )

    unauth_inter = MagicMock()
    unauth_inter.user.id = 111222
    unauth_inter.response.send_message = AsyncMock()

    allowed = await check_interaction_allowed(unauth_inter)
    assert allowed is False
    unauth_inter.response.send_message.assert_awaited_once()
    assert unauth_inter.response.send_message.call_args.kwargs.get("ephemeral") is True
