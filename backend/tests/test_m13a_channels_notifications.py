"""Comprehensive tests for Milestone 13A:
- Timestamp echo fix & bubble splitter
- Standalone notifications, expiration, fulfillment stats & Agent ack tool
- HoloCubic IDLE past-event filtering, unread_count & NotificationAckedEvent reset
- Discord #notify silence, #chat bubble delivery & draft card routing to #notify
- Shared Web/Discord daily main conversation rotation & previous-day continuity
"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from app.agent.bubbles import split_into_bubbles, strip_echoed_timestamps
from app.agent.daily_rotation import (
    archive_stale_daily_conversations,
    build_previous_day_context_block,
    get_active_daily_conversation,
    rotate_daily_conversation,
)
from app.agent.history import load_history_messages
from app.agent.loop import run_agent_chat_sync
from app.agent.schemas import ChatResponse
from app.agent.tools import dispatch_agent_tool
from app.channels.discord.config import update_discord_config
from app.channels.discord.message_handler import handle_discord_message
from app.channels.discord.schemas import DiscordConfigUpdate
from app.core.database import get_db_connection, init_db
from app.core.events import NotificationAckedEvent, ProactiveMessageEvent, event_bus
from app.cubic_gateway.hub import CubicHub
from app.llm.base import LLMChunk, LLMResponse
from app.llm.factory import set_llm_client_override
from app.main import app
from app.notifications.service import (
    acknowledge_notification,
    create_notification,
    expire_stale_notifications,
    get_notification_stats,
)
from app.scheduler.service import cleanup_past_pending_schedules
from fastapi.testclient import TestClient


class _AsyncTypingCtx:
    async def __aenter__(self) -> None:
        return None

    async def __aexit__(self, *args: object) -> None:
        return None


class _MockEchoLLM:
    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.captured: list[list[dict[str, Any]]] = []

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        self.captured.append(messages)
        return LLMResponse(content=self.reply, tool_calls=[], model="mock")

    async def stream_chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[LLMChunk]:
        yield LLMChunk(delta_text=self.reply, tool_calls=[], finish_reason="stop")

    async def test_connection(self) -> tuple[bool, str]:
        return True, "OK"


@pytest.mark.asyncio
async def test_m13a_timestamp_echo_fix_and_history_restore(isolated_test_env: Path) -> None:
    """1. history.py prefixes ONLY user messages, restores ||| to newlines, and strips echoed timestamps."""
    await init_db(isolated_test_env)
    assert strip_echoed_timestamps("[12/16 10:42] [12/16 10:43] 早安呀！|||記得吃早餐") == "早安呀！ ||| 記得吃早餐"
    assert strip_echoed_timestamps("[12/16 10:42] 第一段 ||| [12/16 10:43] 第二段") == "第一段 ||| 第二段"

    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('timezone', 'Asia/Taipei', 0)"
        )
        cur = await db.execute(
            "INSERT INTO conversations (title, channel, is_archived) VALUES ('測試', 'main', 0)"
        )
        conv_id = int(cur.lastrowid or 1)
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, 'user', '早安', '2026-12-16 02:42:00')",
            (conv_id,),
        )
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, 'assistant', '早安呀！|||今天想先忙什麼？', '2026-12-16 02:42:05')",
            (conv_id,),
        )
        await db.commit()

        history = await load_history_messages(db, conv_id)
        assert history[0]["role"] == "user"
        assert history[0]["content"] == "[12/16 10:42] 早安"
        assert history[1]["role"] == "assistant"
        assert "[12/16" not in history[1]["content"]
        # M13C (BUG-013): latest 3 assistant turns preserve ||| when bubble split is enabled
        assert history[1]["content"] == "早安呀！|||今天想先忙什麼？"

        # When bubble split is disabled, ||| is restored to newlines
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('chat_bubble_split_enabled', 'false', 0)"
        )
        await db.commit()
        history_off = await load_history_messages(db, conv_id)
        assert "|||" not in history_off[1]["content"]
        assert history_off[1]["content"] == "早安呀！\n今天想先忙什麼？"


def test_m13a_bubble_splitter_code_block_protection_and_caps() -> None:
    """2. bubbles.py splits on ||| outside code fences, merges when disabled or over max_bubbles."""
    raw = "嗨！|||這段程式碼別切開：\n```python\nx = 'a|||b'\nprint(x)\n```|||最後一句"
    bubbles = split_into_bubbles(raw, enabled=True, max_bubbles=5)
    assert len(bubbles) == 3
    assert bubbles[0] == "嗨！"
    assert "x = 'a|||b'" in bubbles[1]
    assert bubbles[2] == "最後一句"

    # Disabled merges into single element
    disabled = split_into_bubbles("A ||| B ||| C", enabled=False)
    assert len(disabled) == 1
    assert "|||" not in disabled[0]
    assert "A" in disabled[0] and "C" in disabled[0]

    # Cap overflow merges tail cleanly
    capped = split_into_bubbles("1 ||| 2 ||| 3 ||| 4 ||| 5 ||| 6 ||| 7", enabled=True, max_bubbles=4)
    assert len(capped) == 4
    assert capped[:3] == ["1", "2", "3"]
    assert "4" in capped[3] and "7" in capped[3]


@pytest.mark.asyncio
async def test_m13a_notifications_crud_expiry_stats_and_agent_tool(isolated_test_env: Path) -> None:
    """3. notifications/ CRUD, ack NotificationAckedEvent, expiry, stats, and Agent ack tool."""
    await init_db(isolated_test_env)
    acked_events: list[NotificationAckedEvent] = []

    async def _on_ack(ev: NotificationAckedEvent) -> None:
        acked_events.append(ev)

    event_bus.subscribe(NotificationAckedEvent, _on_ack)

    base_now = datetime.now(UTC)
    async with get_db_connection(isolated_test_env) as db:
        n1 = await create_notification(
            db, "proactive", "喝水與伸展提醒", "起來喝杯溫水吧！", ttl_hours=6, now_utc=base_now
        )
        n2 = await create_notification(
            db, "reminder", "繳交帳單", "信用卡今天截止", ttl_hours=6, now_utc=base_now
        )
        n3 = await create_notification(
            db, "proactive", "舊提醒", "已過期測試", ttl_hours=1, now_utc=base_now - timedelta(hours=3)
        )
        n4 = await create_notification(
            db, "proactive", "伸展肩膀提醒", "動動脖子放鬆一下", ttl_hours=6, now_utc=base_now
        )

        # Auto-expire stale n3 (already lazily expired on n4 creation)
        await expire_stale_notifications(db, now_utc=base_now)
        n3_row = await (await db.execute("SELECT status, ack_channel FROM notifications WHERE id = ?", (n3.id,))).fetchone()
        assert n3_row is not None and n3_row["status"] == "expired" and n3_row["ack_channel"] == "system"

        # Ack n1 as done via service -> emits NotificationAckedEvent
        res_done = await acknowledge_notification(db, n1.id, "done", channel="web", now_utc=base_now)
        assert res_done is not None and res_done.status == "done"
        assert len(acked_events) == 1
        assert acked_events[0].notification_id == n1.id

        # Ack n2 as dismissed
        res_dis = await acknowledge_notification(db, n2.id, "dismissed", channel="web", now_utc=base_now)
        assert res_dis is not None and res_dis.status == "dismissed"

        # Agent tool natural chat acknowledgement matches pending n4 by keyword
        tool_out = await dispatch_agent_tool(
            db,
            "acknowledge_notification",
            {"status": "done", "keyword": "伸展"},
            channel="discord",
        )
        assert tool_out.data["status"] == "acknowledged"
        assert tool_out.data["notification"]["id"] == n4.id
        assert tool_out.data["notification"]["ack_channel"] == "discord"

        # Stats: done=2 (n1, n4), dismissed=1 (n2), expired=1 (n3) -> rate = 2 / 4 = 0.5
        stats = await get_notification_stats(db, days=30, now_utc=base_now)
        assert stats.done == 2
        assert stats.dismissed == 1
        assert stats.expired == 1
        assert stats.pending == 0
        assert stats.completion_rate == 0.5
        assert stats.by_source_type["proactive"].done == 2
        assert stats.by_source_type["reminder"].dismissed == 1

    # Verify REST API endpoints
    with TestClient(app) as client:
        list_r = client.get("/api/v1/notifications?status=all")
        assert list_r.status_code == 200
        assert list_r.json()["pending_count"] == 0
        stats_r = client.get("/api/v1/notifications/stats?days=30")
        assert stats_r.status_code == 200
        assert stats_r.json()["completion_rate"] == 0.5


@pytest.mark.asyncio
async def test_m13a_cubic_idle_filters_past_events_and_tracks_unread_notifications(
    isolated_test_env: Path,
) -> None:
    """4. HoloCubic IDLE excludes expired past schedules (天文社星趴), syncs unread_count, resets on ack."""
    await init_db(isolated_test_env)
    now_utc = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)

    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            "INSERT INTO schedule_items (kind, title, start_at, end_at, status) VALUES ('schedule', '天文社星趴', '2026-12-10T18:00:00Z', '2026-12-10T21:00:00Z', 'pending')"
        )
        await db.execute(
            "INSERT INTO schedule_items (kind, title, start_at, end_at, status) VALUES ('schedule', '晚間讀書會', '2026-12-16T14:00:00Z', '2026-12-16T15:00:00Z', 'pending')"
        )
        await db.commit()
        n_active = await create_notification(
            db, "proactive", "喝水提醒", "喝水囉", ttl_hours=6, now_utc=now_utc
        )

        hub = CubicHub()
        hub.bind_event_bus()
        await hub.refresh_idle_context(now_utc=now_utc)
        idle_payload = hub.state_machine.build_idle_payload()
        assert "天文社星趴" not in idle_payload["next_event"]
        assert "晚間讀書會" in idle_payload["next_event"]
        assert idle_payload["unread_count"] == 1

        # Push AGENT_NOTIFY with notification_id -> then ack -> immediately returns to IDLE with unread=0
        await event_bus.publish(
            ProactiveMessageEvent(
                rule_id=1,
                rule_name="喝水提醒",
                notification_id=n_active.id,
                content="喝水囉",
            )
        )
        assert hub.state_machine.current_state == "AGENT_NOTIFY"
        assert hub.state_machine.last_notify_payload.get("notification_id") == n_active.id

        await acknowledge_notification(db, n_active.id, "done", channel="web", now_utc=now_utc)
        assert hub.state_machine.current_state == "IDLE"
        assert hub.state_machine.unread_count == 0

        # Startup cleanup marks historical past pending schedules as done
        cleaned = await cleanup_past_pending_schedules(db, now_utc=now_utc)
        assert cleaned == 1
        st_row = await (
            await db.execute("SELECT status FROM schedule_items WHERE title = '天文社星趴'")
        ).fetchone()
        assert st_row is not None and st_row["status"] == "done"


@pytest.mark.asyncio
async def test_m13a_discord_notify_silence_and_draft_card_routing(isolated_test_env: Path) -> None:
    """5. Discord ignores #notify messages, routes draft cards to #notify, and falls back when unset."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        await update_discord_config(
            db,
            DiscordConfigUpdate(
                enabled=True,
                allowed_user_id="1001",
                notify_channel_id="2002",
                chat_channel_id="3003",
            ),
        )

    bot_user = MagicMock()
    bot_user.id = 9999
    notify_ch = MagicMock()
    notify_ch.id = 2002
    notify_ch.send = AsyncMock()
    notify_ch.typing = MagicMock(return_value=_AsyncTypingCtx())

    chat_ch = MagicMock()
    chat_ch.id = 3003
    chat_ch.type = "text"
    chat_ch.send = AsyncMock()
    chat_ch.typing = MagicMock(return_value=_AsyncTypingCtx())

    client = MagicMock()
    client.user = bot_user
    client.get_channel.side_effect = lambda cid: notify_ch if cid == 2002 else chat_ch

    # A. Message in dedicated #notify (even @mentioned) MUST be strictly ignored
    notify_msg = MagicMock()
    notify_msg.author.id = 1001
    notify_msg.channel = notify_ch
    notify_msg.mentions = [bot_user]
    notify_msg.content = "<@9999> 我喝完水了"
    notify_msg.reply = AsyncMock()

    with patch("app.channels.discord.message_handler.run_agent_chat_sync", new_callable=AsyncMock) as mock_run:
        await handle_discord_message(client, notify_msg)
        mock_run.assert_not_awaited()
        notify_msg.reply.assert_not_awaited()

    # B. Message in #chat with bubbles + transaction_drafts -> bubbles go to #chat, draft card goes to #notify
    chat_msg = MagicMock()
    chat_msg.author.id = 1001
    chat_msg.channel = chat_ch
    chat_msg.mentions = []
    chat_msg.content = "午餐便當 120 元"
    chat_msg.reply = AsyncMock()

    fake_resp = ChatResponse(
        conversation_id=1,
        reply="好喔！|||已幫你開好草稿去通知頻道確認囉",
        bubbles=["好喔！", "已幫你開好草稿去通知頻道確認囉"],
        steps_used=2,
        transaction_drafts=[{"id": 7, "title": "午餐便當", "amount": 120.0, "status": "pending"}],
    )
    with (
        patch("app.channels.discord.message_handler.run_agent_chat_sync", AsyncMock(return_value=fake_resp)),
        patch("app.channels.discord.message_handler.asyncio.sleep", new_callable=AsyncMock),
        patch("app.channels.discord.message_handler.build_draft_embed", return_value="MOCK_EMBED"),
        patch("app.channels.discord.message_handler.create_draft_confirm_view", return_value="MOCK_VIEW"),
    ):
        await handle_discord_message(client, chat_msg)
        # Bubble 1 via reply (no embed), Bubble 2 via chat_ch.send (no embed)
        chat_msg.reply.assert_awaited_once_with("好喔！", mention_author=False)
        chat_ch.send.assert_awaited_once_with("已幫你開好草稿去通知頻道確認囉")
        # Draft card sent ONLY to #notify
        notify_ch.send.assert_awaited_once_with(embed="MOCK_EMBED", view="MOCK_VIEW")

    # C. Unset notify_channel_id -> draft card gracefully falls back inline in #chat
    async with get_db_connection(isolated_test_env) as db:
        await update_discord_config(db, DiscordConfigUpdate(notify_channel_id=""))
    chat_msg.reply.reset_mock()
    chat_ch.send.reset_mock()
    notify_ch.send.reset_mock()

    with (
        patch("app.channels.discord.message_handler.run_agent_chat_sync", AsyncMock(return_value=fake_resp)),
        patch("app.channels.discord.message_handler.asyncio.sleep", new_callable=AsyncMock),
        patch("app.channels.discord.message_handler.build_draft_embed", return_value="MOCK_EMBED"),
        patch("app.channels.discord.message_handler.create_draft_confirm_view", return_value="MOCK_VIEW"),
    ):
        await handle_discord_message(client, chat_msg)
        notify_ch.send.assert_not_awaited()
        chat_ch.send.assert_awaited_once_with(
            "已幫你開好草稿去通知頻道確認囉", embed="MOCK_EMBED", view="MOCK_VIEW"
        )


@pytest.mark.asyncio
async def test_m13a_daily_shared_rotation_protection_and_continuity(isolated_test_env: Path) -> None:
    """6. Daily 04:00 rotation with 2h night-owl guard, Web/Discord shared thread, and 48h continuity."""
    await init_db(isolated_test_env)

    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('timezone', 'Asia/Taipei', 0)"
        )
        await db.commit()

        # Night-owl chat at 03:50 Asia/Taipei (yesterday 19:50 UTC) -> always within 48h lookback
        base_day = datetime.now(UTC).date() - timedelta(days=1)
        night_utc = datetime(base_day.year, base_day.month, base_day.day, 19, 50, tzinfo=UTC)
        c1 = await get_active_daily_conversation(db, create_if_missing=True, now_utc=night_utc)
        assert c1 is not None and c1.channel == "main" and c1.title == f"{base_day.isoformat()} 對話"
        t_msg1 = night_utc.strftime("%Y-%m-%d %H:%M:%S")
        t_msg2 = (night_utc + timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M:%S")
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, 'user', '昨晚熬夜修完資料庫了', ?)",
            (c1.id, t_msg1),
        )
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, 'assistant', '辛苦了！|||早點睡喔', ?)",
            (c1.id, t_msg2),
        )
        await db.commit()

        # Case A: 04:10 Asia/Taipei (20 min later) -> crossed 04:00 BUT idle < 2h -> MUST NOT archive!
        just_after_4am = night_utc + timedelta(minutes=20)
        archived_0 = await archive_stale_daily_conversations(db, now_utc=just_after_4am)
        assert archived_0 == 0
        still_same = await get_active_daily_conversation(db, create_if_missing=False, now_utc=just_after_4am)
        assert still_same is not None and still_same.id == c1.id

        # Case B: Morning startup at 08:30 Asia/Taipei (idle >= 2h & crossed 04:00) -> archives c1, no empty thread
        morning_utc = night_utc + timedelta(hours=4, minutes=40)
        archived_1 = await archive_stale_daily_conversations(db, now_utc=morning_utc)
        assert archived_1 == 1
        none_yet = await get_active_daily_conversation(db, create_if_missing=False, now_utc=morning_utc)
        assert none_yet is None

        # Case C: Web (channel="main") & Discord share the exact same new daily thread + inject previous-day continuity
        mock_llm = _MockEchoLLM("[12/16 08:31] 早安！|||昨晚修資料庫很順利吧")
        set_llm_client_override(mock_llm)

        web_resp = await run_agent_chat_sync(db, user_message="早安", channel="main")
        assert web_resp.conversation_id != c1.id
        assert not web_resp.reply.startswith("[12/16")
        assert web_resp.bubbles == ["早安！", "昨晚修資料庫很順利吧"]

        # Continuity block injected into System Prompt while msg_count < 6
        sys_prompt = mock_llm.captured[0][0]["content"]
        assert "Previous Conversation Continuity" in sys_prompt
        assert "昨晚熬夜修完資料庫了" in sys_prompt

        # Discord resolves the exact same shared main conversation
        discord_conv = await get_active_daily_conversation(db, create_if_missing=True)
        assert discord_conv is not None and discord_conv.id == web_resp.conversation_id

        # Between 6 and 15 messages, continuity narrows to a compact <=120-char tail memo; >=16 stops injecting
        compact_block = await build_previous_day_context_block(
            db, web_resp.conversation_id, current_msg_count=6
        )
        assert "Previous Day Tail Memo" in compact_block
        assert "昨晚熬夜修完資料庫了" in compact_block
        empty_block = await build_previous_day_context_block(
            db, web_resp.conversation_id, current_msg_count=16
        )
        assert empty_block == ""

        # Case D: Manual rotate archives current main and opens a fresh shared main thread
        rotated = await rotate_daily_conversation(db)
        assert rotated.id != web_resp.conversation_id
        assert rotated.channel == "main"
        old_row = await (
            await db.execute("SELECT is_archived FROM conversations WHERE id = ?", (web_resp.conversation_id,))
        ).fetchone()
        assert old_row is not None and int(old_row["is_archived"]) == 1
