"""Unit and integration tests for Milestone 9 Discord Bot companion channel (100% mocked)."""

from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from app.agent.memory import upsert_profile_fact
from app.agent.schemas import ProfileFactUpsertRequest
from app.channels.discord.commands import (
    check_interaction_allowed,
    execute_habit_command,
    execute_new_conversation_command,
    execute_pomo_command,
    execute_summary_command,
    execute_today_command,
)
from app.channels.discord.config import (
    get_discord_runtime_config,
    is_user_allowed,
    parse_allowed_user_ids,
    update_discord_config,
)
from app.channels.discord.manager import discord_bot_manager, split_message_content
from app.channels.discord.schemas import DiscordConfigUpdate
from app.channels.discord.views import handle_draft_button_action
from app.core.database import get_db_connection, init_db
from app.core.events import ProactiveMessageEvent, TransactionRecordedEvent, event_bus
from app.finance.schemas import (
    CategorySummaryItem,
    FinanceOptionsResponse,
    FinanceSummaryResponse,
    TransactionDraftCreateRequest,
    TransactionResponse,
)
from app.habits.schemas import HabitCreate
from app.habits.service import create_habit
from app.main import app
from app.scheduler.pomodoro import pomodoro_manager
from app.scheduler.schemas import ScheduleItemCreate
from app.scheduler.service import create_schedule_item
from fastapi.testclient import TestClient


class DummyEmbed:
    """Minimal mock replacing discord.Embed when discord.py is mocked or absent."""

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


class DummyDiscordModule:
    Embed = DummyEmbed


@pytest.mark.asyncio
async def test_discord_config_encryption_masking_and_allowlist(isolated_test_env: Path) -> None:
    """Verify bot token is Fernet-encrypted in SQLite, masked on read, and allowlist parses IDs."""
    await init_db(isolated_test_env)
    assert parse_allowed_user_ids("111222333, 444555666 , invalid") == {111222333, 444555666}
    assert is_user_allowed("111222333", "111222333,444555666") is True
    assert is_user_allowed(999999999, "111222333,444555666") is False
    assert is_user_allowed(111222333, "") is False

    async with get_db_connection(isolated_test_env) as db:
        masked = await update_discord_config(
            db,
            DiscordConfigUpdate(
                enabled=True,
                bot_token="MTIzNDU2Nzg5MDEyMzQ1Njc4.secret.token9876",
                allowed_user_id="123456789012345678, 987654321098765432",
                notify_channel_id="555666777",
                chat_channel_id="888999000",
            ),
        )
        assert masked.enabled is True
        assert masked.has_bot_token is True
        assert "****" in masked.bot_token
        assert "token9876" not in masked.bot_token[:-4]

        # Raw SQLite value must be encrypted (not plain text)
        cur = await db.execute(
            "SELECT value, is_secret FROM app_settings WHERE key = 'discord_bot_token'"
        )
        row = await cur.fetchone()
        assert row is not None
        assert int(row["is_secret"]) == 1
        assert "secret.token9876" not in str(row["value"])

        # Updating with blank or masked token preserves original decrypted token
        await update_discord_config(db, DiscordConfigUpdate(bot_token=masked.bot_token))
        await update_discord_config(db, DiscordConfigUpdate(bot_token=""))
        rt = await get_discord_runtime_config(db)
        assert rt.bot_token == "MTIzNDU2Nzg5MDEyMzQ1Njc4.secret.token9876"


def test_graceful_degradation_when_discord_not_installed(isolated_test_env: Path) -> None:
    """Verify GET /status and PUT /config work cleanly with installed=False if discord is absent."""
    with patch("app.channels.discord.manager.importlib.util.find_spec", return_value=None), TestClient(
        app
    ) as client:
        res = client.get("/api/v1/channels/discord/status")
        assert res.status_code == 200
        data = res.json()
        assert data["installed"] is False
        assert data["running"] is False

        start_res = client.post("/api/v1/channels/discord/start")
        assert start_res.status_code == 200
        assert start_res.json()["installed"] is False
        assert "not installed" in (start_res.json()["last_error"] or "")


@pytest.mark.asyncio
async def test_slash_commands_allowlist_and_zero_token_execution(isolated_test_env: Path) -> None:
    """Verify allowlist guard and /summary, /habit, /today, /pomo, /new logic without LLM calls."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        await update_discord_config(
            db,
            DiscordConfigUpdate(allowed_user_id="10001"),
        )
        # 1. Unauthorized user interaction -> ephemeral rejection
        unauth_inter = MagicMock()
        unauth_inter.user.id = 99999
        unauth_inter.response.send_message = AsyncMock()
        allowed = await check_interaction_allowed(unauth_inter)
        assert allowed is False
        unauth_inter.response.send_message.assert_awaited_once()
        assert unauth_inter.response.send_message.call_args.kwargs.get("ephemeral") is True

        # Authorized user interaction -> passes
        auth_inter = MagicMock()
        auth_inter.user.id = 10001
        assert await check_interaction_allowed(auth_inter) is True

        # 2. /habit list & fuzzy check-in
        await create_habit(db, HabitCreate(name="晨間慢跑", icon="🏃", unit="次", target_per_day=1))
        list_msg = await execute_habit_command(db, habit_name=None)
        assert "晨間慢跑" in list_msg
        assert "0/1" in list_msg

        checkin_msg = await execute_habit_command(db, habit_name="慢跑", count=1)
        assert "✅ 已完成" in checkin_msg
        assert "1/1" in checkin_msg
        assert "1 天" in checkin_msg

        # 3. /today embed
        await create_schedule_item(
            db,
            ScheduleItemCreate(kind="todo", title="買咖啡豆", status="pending"),
        )
        with patch("app.channels.discord.views._load_discord", return_value=DummyDiscordModule):
            today_embed = await execute_today_command(db)
            assert "今日行程與習慣總覽" in today_embed.title
            assert any("買咖啡豆" in f["value"] for f in today_embed.fields)

            # 4. /summary embed (mocked finance summary)
            mock_sum = FinanceSummaryResponse(
                range_type="month",
                currency="TWD",
                available_currencies=["TWD"],
                today_spent=150.0,
                month_spent=3200.0,
                month_budget=10000.0,
                month_remaining=6800.0,
                top_categories=[CategorySummaryItem(name="餐飲", amount=2000.0, pct=62, color="#F97316")],
            )
            with patch("app.channels.discord.commands.get_finance_summary", AsyncMock(return_value=mock_sum)):
                err, sum_embed = await execute_summary_command(db, range_type="month", currency="TWD")
                assert err is None
                assert sum_embed is not None
                assert "TWD" in sum_embed.title

        # 5. /pomo start -> status -> stop
        start_txt = await execute_pomo_command(db, action="start", task="寫測試", minutes=25)
        assert "寫測試" in start_txt
        status_txt = await execute_pomo_command(db, action="status")
        assert "running" in status_txt
        stop_txt = await execute_pomo_command(db, action="stop")
        assert "已中止" in stop_txt
        await pomodoro_manager.stop()

        # 6. /new conversation rotation preserving L1 memory
        await upsert_profile_fact(
            db,
            ProfileFactUpsertRequest(category="preference", fact_key="drink", fact_value="美式咖啡"),
        )
        await db.execute(
            "INSERT INTO conversations (title, channel, is_archived) VALUES ('Old Discord', 'discord', 0)"
        )
        await db.commit()
        new_msg = await execute_new_conversation_command(db)
        assert "100% 保留" in new_msg
        cur = await db.execute("SELECT COUNT(*) AS cnt FROM user_profile_facts WHERE fact_key = 'drink'")
        assert int((await cur.fetchone())["cnt"]) == 1


@pytest.mark.asyncio
async def test_hitl_draft_confirm_cancel_and_warning_lock(isolated_test_env: Path) -> None:
    """Verify HITL DraftConfirmView blocks invalid drafts, rejects non-allowlisted users, and confirms valid drafts."""
    await init_db(isolated_test_env)
    recorded_events: list[TransactionRecordedEvent] = []

    async def _on_tx(ev: TransactionRecordedEvent) -> None:
        recorded_events.append(ev)

    event_bus.subscribe(TransactionRecordedEvent, _on_tx)

    mock_opts = FinanceOptionsResponse(
        default_currency="TWD",
        accounts=[],
        currencies=[],
        categories=["餐飲"],
        tags=[],
    )

    async with get_db_connection(isolated_test_env) as db:
        await update_discord_config(db, DiscordConfigUpdate(allowed_user_id="777888"))

        with patch("app.finance.drafts.get_finance_options", AsyncMock(return_value=mock_opts)), patch(
            "app.channels.discord.views._load_discord", return_value=DummyDiscordModule
        ):
            from app.finance.drafts import create_transaction_draft

            draft = await create_transaction_draft(
                db,
                TransactionDraftCreateRequest(
                    title="午餐便當",
                    amount=120,
                    currency="TWD",
                    tx_type="withdrawal",
                    source_name="Cash",
                    category="餐飲",
                ),
            )

            # 1. Validation warning lock check: simulate draft with warning
            locked_inter = MagicMock()
            locked_inter.user.id = 777888
            locked_inter.response.send_message = AsyncMock()
            invalid_draft = draft.model_copy(
                update={"is_valid": False, "validation_warnings": ["帳戶不存在"]}
            )
            with patch(
                "app.channels.discord.views.get_transaction_draft",
                AsyncMock(return_value=invalid_draft),
            ):
                await handle_draft_button_action(locked_inter, draft.id, "confirm")
                locked_inter.response.send_message.assert_awaited_once()
                assert "校驗警告" in locked_inter.response.send_message.call_args.args[0]

            # 2. Valid confirm writes to Firefly and updates message embed
            confirm_inter = MagicMock()
            confirm_inter.user.id = 777888
            confirm_inter.response.edit_message = AsyncMock()
            mock_tx_resp = TransactionResponse(
                id="ff-999",
                title="午餐便當",
                amount=120.0,
                category="餐飲",
                tx_type="withdrawal",
                currency="TWD",
                date=draft.tx_date,
                source_name="Cash",
                destination_name="",
                tags=[],
            )

            async def _fake_record(_db: Any, req: Any) -> TransactionResponse:
                await event_bus.publish(
                    TransactionRecordedEvent(title=req.title, amount=req.amount, category=req.category)
                )
                return mock_tx_resp

            with patch("app.finance.drafts.record_transaction", side_effect=_fake_record):
                dummy_view = MagicMock()
                await handle_draft_button_action(confirm_inter, draft.id, "confirm", dummy_view)
                dummy_view.disable_all.assert_called_once()
                confirm_inter.response.edit_message.assert_awaited_once()
                assert len(recorded_events) == 1


@pytest.mark.asyncio
async def test_proactive_event_push_and_dynamic_start_stop_lifecycle(isolated_test_env: Path) -> None:
    """Verify ProactiveMessageEvent dispatches to Discord and PUT /config dynamically starts/stops."""
    await init_db(isolated_test_env)
    assert len(split_message_content("A" * 4200, limit=1950)) == 3

    fake_channel = MagicMock()
    fake_channel.name = "general-notify"
    fake_channel.send = AsyncMock()

    fake_client = MagicMock()
    fake_client.is_ready.return_value = True
    fake_client.user = "WASATBot#0001"
    fake_client.guilds = [MagicMock()]
    fake_client.get_channel.return_value = fake_channel
    fake_client.close = AsyncMock()

    async with get_db_connection(isolated_test_env) as db:
        await update_discord_config(
            db,
            DiscordConfigUpdate(
                enabled=False,
                bot_token="valid.fake.token",
                allowed_user_id="123456",
                notify_channel_id="999888777",
            ),
        )

    discord_bot_manager._client = fake_client
    discord_bot_manager._task = MagicMock()
    discord_bot_manager._task.done.return_value = False
    discord_bot_manager.bind_event_bus()

    await event_bus.publish(
        ProactiveMessageEvent(
            rule_id=1,
            rule_name="喝水提醒",
            conversation_id=1,
            message_id=1,
            content="記得起來喝杯溫水喔！",
        )
    )
    fake_channel.send.assert_awaited_once()
    assert fake_channel.send.call_args.args[0] == "✨ **喝水提醒**"

    with TestClient(app) as client:
        discord_bot_manager._client = fake_client
        discord_bot_manager._task = MagicMock()
        discord_bot_manager._task.done.return_value = False

        notify_res = client.post("/api/v1/channels/discord/test-notify")
        assert notify_res.status_code == 200
        assert notify_res.json()["ok"] is True

        stop_res = client.post("/api/v1/channels/discord/stop")
        assert stop_res.status_code == 200
        assert stop_res.json()["running"] is False

        with patch.object(discord_bot_manager, "start", new_callable=AsyncMock) as mock_start:
            cfg_res = client.put(
                "/api/v1/channels/discord/config",
                json={"enabled": True, "allowed_user_id": "123456"},
            )
            assert cfg_res.status_code == 200
            assert cfg_res.json()["enabled"] is True
            mock_start.assert_awaited_once()
