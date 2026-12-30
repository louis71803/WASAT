"""Milestone 15E.3 tests: unified Web & Discord reply-context prefixing and fallbacks."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from app.agent.bubbles import strip_echoed_timestamps
from app.agent.reply_context import (
    format_reply_prefix,
    prepend_reply_prefix,
    resolve_web_reply_prefix,
    sanitize_reply_snippet,
)
from app.channels.discord.message_handler import handle_discord_message
from app.channels.discord.notify_dispatch import dispatch_proactive_to_discord
from app.channels.discord.reactions import (
    lookup_bot_message,
    lookup_message_reply_meta,
    record_bot_message,
)
from app.channels.discord.reply_context import extract_discord_reply_prefix
from app.core.database import get_db_connection, init_db
from app.core.events import ProactiveMessageEvent
from app.llm.base import LLMResponse
from app.llm.factory import set_llm_client_override
from app.main import app
from httpx import ASGITransport, AsyncClient


class _SpyChatLLM:
    """Captures incoming messages sent to the chat LLM."""

    def __init__(self) -> None:
        self.recorded_messages: list[list[dict[str, Any]]] = []

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: Any = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        self.recorded_messages.append(messages)
        return LLMResponse(content="收到你的回覆囉！")


class DeletedReferencedMessage:
    """Stub mimicking discord.DeletedReferencedMessage."""

    def __init__(self, message_id: int) -> None:
        self.id = message_id


def test_sanitize_and_format_reply_prefix() -> None:
    """Nested quotes are stripped, emojis preserved, ||| and newlines flattened, and >160 chars truncated."""
    nested = (
        "[引用回覆 Pollux 14:10：「[附件：invoice.pdf]」]\n"
        "[引用回覆 你的先前訊息 14:12：「上一層」]\n"
        "早安 ☕✨\n這句有 ||| 氣泡分隔\n\n還有換行！"
    )
    assert sanitize_reply_snippet(nested) == "早安 ☕✨ 這句有 氣泡分隔 還有換行！"

    long_text = "🎉" + ("測試字元" * 60)
    truncated = sanitize_reply_snippet(long_text, max_len=160)
    assert len(truncated) <= 160
    assert truncated.startswith("🎉")
    assert truncated.endswith("…")

    with_notif = format_reply_prefix(
        speaker="Pollux", snippet="記得喝水 💧", time_str="14:30", notification_id=42
    )
    assert with_notif == "[引用回覆 Pollux 14:30 | 通知 #42：「記得喝水 💧」]"

    no_time = format_reply_prefix(speaker="Castor", snippet="開會別遲到")
    assert no_time == "[引用回覆 Castor：「開會別遲到」]"
    assert prepend_reply_prefix("好喔！", no_time) == "[引用回覆 Castor：「開會別遲到」]\n好喔！"
    assert prepend_reply_prefix("", no_time) == no_time
    assert strip_echoed_timestamps(with_notif) == with_notif

    # Pure GIF / image CDN URLs prettify cleanly to [GIF 動圖]
    giphy = "https://media2.giphy.com/media/v1.Y2lkPTc5MGI3NjExXBncTExNGFrYyZlcD12MV9naWZzX3NlYXJjaCZjdD1n/abc123/giphy.gif"
    tenor = "https://media.tenor.com/abcdef123456AAAAd/funny-cat.gif"
    klipy = "https://static.klipy.com/ii/xyz/999"
    webp = "https://cdn.example.com/stickers/happy-wave.webp?size=512"
    assert sanitize_reply_snippet(giphy) == "[GIF 動圖]"
    assert sanitize_reply_snippet(tenor) == "[GIF 動圖]"
    assert sanitize_reply_snippet(klipy) == "[GIF 動圖]"
    assert sanitize_reply_snippet(webp) == "[GIF 動圖]"

    # Embedded >48-char non-GIF URLs shorten to https://<host>/… while short URLs stay intact
    embedded = "這篇教學很清楚 https://docs.example.com/guides/2026/12/very-long-article-slug-with-extra-query?ref=chat 可以參考"
    assert sanitize_reply_snippet(embedded) == "這篇教學很清楚 https://docs.example.com/… 可以參考"
    short_url = "看這邊 https://example.com/ok"
    assert sanitize_reply_snippet(short_url) == short_url


@pytest.mark.asyncio
async def test_resolve_web_reply_prefix_bubbles_attachments_and_notification() -> None:
    """Resolves single-bubble override, pure-attachment fallback, and matching pending notification_id."""
    await init_db()
    async with get_db_connection() as db:
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('timezone', 'Asia/Taipei', 0)"
        )
        p_cur = await db.execute(
            "INSERT INTO personas (name, content_md, is_active) VALUES ('Pollux', '# Pollux', 1)"
        )
        pid = int(p_cur.lastrowid or 1)
        c_cur = await db.execute(
            "INSERT INTO conversations (title, channel, persona_id) VALUES ('Daily', 'main', ?)",
            (pid,),
        )
        conv_id = int(c_cur.lastrowid or 1)

        now_utc = datetime.now(UTC)
        msg_ts = now_utc.strftime("%Y-%m-%d %H:%M:%S")
        local_hhmm = (now_utc + timedelta(hours=8)).strftime("%H:%M")

        m1 = int((await db.execute(
            "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, 'assistant', ?, ?)",
            (conv_id, "第一顆氣泡 ||| 該起來伸展喝水囉 💧", msg_ts),
        )).lastrowid or 1)
        n1 = int((await db.execute(
            """
            INSERT INTO notifications (source_type, title, message, status, created_at)
            VALUES ('proactive', '喝水提醒', '該起來伸展喝水囉', 'pending', ?)
            """,
            (now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),),
        )).lastrowid or 1)

        # Pure attachment user message (no text content)
        m2 = int((await db.execute(
            "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, 'user', '', ?)",
            (conv_id, msg_ts),
        )).lastrowid or 2)
        await db.execute(
            """
            INSERT INTO message_attachments (
                conversation_id, message_id, filename, mime_type, kind, storage_path, expires_at, created_at
            ) VALUES (?, ?, 'receipt_01.jpg', 'image/jpeg', 'image', '2026-12/r.jpg', '2027-01-30', ?)
            """,
            (conv_id, m2, msg_ts),
        )
        await db.commit()

        # Single-bubble override + pending notification auto-match
        pref_bubble = await resolve_web_reply_prefix(db, conv_id, m1, "該起來伸展喝水囉 💧")
        assert pref_bubble == f"[引用回覆 Pollux {local_hhmm} | 通知 #{n1}：「該起來伸展喝水囉 💧」]"

        # Pure attachment message fallback
        pref_att = await resolve_web_reply_prefix(db, conv_id, m2, None)
        assert pref_att == f"[引用回覆 你的先前訊息 {local_hhmm}：「[附件：receipt_01.jpg]」]"

        # Wrong conversation_id rejected cleanly
        assert await resolve_web_reply_prefix(db, conv_id + 999, m1, "x") is None
        assert await resolve_web_reply_prefix(db, conv_id, None, None) is None


@pytest.mark.asyncio
async def test_web_chat_endpoint_applies_reply_prefix_and_preserves_plain_chat() -> None:
    """POST /api/v1/agent/chat injects reply prefix into LLM & DB, leaving plain chat untouched."""
    await init_db()
    spy = _SpyChatLLM()
    set_llm_client_override(spy)

    async with get_db_connection() as db:
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('timezone', 'Asia/Taipei', 0)"
        )
        p_row = await (await db.execute("SELECT id, name FROM personas ORDER BY id ASC LIMIT 1")).fetchone()
        pid = int(p_row["id"]) if p_row else 1
        pname = str(p_row["name"]) if p_row else "夥伴"
        conv_id = int((await db.execute(
            "INSERT INTO conversations (title, channel, persona_id) VALUES ('Web', 'main', ?)", (pid,)
        )).lastrowid or 1)
        asst_msg_id = int((await db.execute(
            "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'assistant', ?)",
            (conv_id, "午餐吃了嗎？ ||| 記得記錄花費喔"),
        )).lastrowid or 1)
        await db.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        r1 = await client.post(
            "/api/v1/agent/chat",
            json={
                "message": "吃了拉麵 260 元",
                "conversation_id": conv_id,
                "channel": "main",
                "stream": False,
                "reply_to_message_id": asst_msg_id,
                "reply_to_snippet": "記得記錄花費喔",
            },
        )
        assert r1.status_code == 200
        r2 = await client.post(
            "/api/v1/agent/chat",
            json={
                "message": "普通訊息無引用",
                "conversation_id": conv_id,
                "channel": "main",
                "stream": False,
            },
        )
        assert r2.status_code == 200

    async with get_db_connection() as db:
        rows = await (await db.execute(
            "SELECT content FROM messages WHERE conversation_id = ? AND role = 'user' ORDER BY id ASC",
            (conv_id,),
        )).fetchall()
    assert len(rows) == 2
    assert rows[0]["content"].startswith(f"[引用回覆 {pname} ")
    assert "：「記得記錄花費喔」]\n吃了拉麵 260 元" in rows[0]["content"]
    assert rows[1]["content"] == "普通訊息無引用"
    # Verify LLM also saw the reply prefix on the first turn
    first_turn_user_msgs = [m["content"] for m in spy.recorded_messages[0] if m.get("role") == "user"]
    assert any("：「記得記錄花費喔」]\n吃了拉麵 260 元" in str(c) for c in first_turn_user_msgs)


@pytest.mark.asyncio
async def test_discord_reply_prefix_resolved_fetch_deleted_and_media() -> None:
    """Discord extractor handles resolved+notif_id=42, fetch_message fallback, deleted/NotFound, and media."""
    await init_db()
    async with get_db_connection() as db:
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('timezone', 'Asia/Taipei', 0)"
        )
        p_cur = await db.execute(
            "INSERT INTO personas (name, content_md, is_active) VALUES ('Castor', '# Castor', 1)"
        )
        pid = int(p_cur.lastrowid or 1)
        await db.commit()

        # 1. Resolved bot message with cached notification_id=42 (and verify 2-tuple backward compat)
        record_bot_message("88001", 10, "該起來喝水了", persona_id=pid, notification_id=42)
        assert lookup_bot_message("88001") == (10, "該起來喝水了")
        meta = lookup_message_reply_meta("88001")
        assert meta is not None and meta["notification_id"] == 42

        ref_time = datetime(2026, 12, 30, 6, 30, tzinfo=UTC)  # 14:30 Asia/Taipei
        resolved_msg = SimpleNamespace(
            id=88001, content="該起來喝水了 💧", author=SimpleNamespace(id=999, display_name="Bot"),
            created_at=ref_time, attachments=[], stickers=[],
        )
        incoming = SimpleNamespace(
            author=SimpleNamespace(id=1001),
            reference=SimpleNamespace(message_id=88001, resolved=resolved_msg),
            channel=SimpleNamespace(fetch_message=AsyncMock()),
        )
        pref1 = await extract_discord_reply_prefix(db, incoming, bot_user_id=999)
        assert pref1 == "[引用回覆 Castor 14:30 | 通知 #42：「該起來喝水了 💧」]"

        # 2. Fallback to fetch_message when reference.resolved is None (self-reply + pure attachments)
        fetched_msg = SimpleNamespace(
            id=88002, content="", author=SimpleNamespace(id=1001, display_name="Me"),
            created_at=ref_time, attachments=[SimpleNamespace(filename="a.png"), SimpleNamespace(filename="b.png")],
            stickers=[],
        )
        incoming_fetch = SimpleNamespace(
            author=SimpleNamespace(id=1001),
            reference=SimpleNamespace(message_id=88002, resolved=None),
            channel=SimpleNamespace(fetch_message=AsyncMock(return_value=fetched_msg)),
        )
        pref2 = await extract_discord_reply_prefix(db, incoming_fetch, bot_user_id=999)
        assert pref2 == "[引用回覆 你的先前訊息 14:30：「[附件：2 個檔案]」]"

        # 3. DeletedReferencedMessage and NotFound gracefully return None
        incoming_deleted = SimpleNamespace(
            author=SimpleNamespace(id=1001),
            reference=SimpleNamespace(message_id=88003, resolved=DeletedReferencedMessage(88003)),
            channel=SimpleNamespace(fetch_message=AsyncMock(side_effect=RuntimeError("404 NotFound"))),
        )
        assert await extract_discord_reply_prefix(db, incoming_deleted, bot_user_id=999) is None

        # 4. No reference returns None
        incoming_plain = SimpleNamespace(author=SimpleNamespace(id=1001), reference=None, channel=SimpleNamespace())
        assert await extract_discord_reply_prefix(db, incoming_plain, bot_user_id=999) is None


@pytest.mark.asyncio
async def test_discord_proactive_chat_push_caches_notif_id_and_handler_prepends_reply() -> None:
    """#chat proactive push caches notification_id and handle_discord_message prepends reply prefix."""
    await init_db()
    async with get_db_connection() as db:
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('discord_allowed_user_id', '1001', 0)"
        )
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('discord_notify_channel_id', '5001', 0)"
        )
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('discord_chat_channel_id', '5002', 0)"
        )
        await db.commit()

        notify_ch = SimpleNamespace(id=5001, name="notify", send=AsyncMock(return_value=SimpleNamespace(id=9101)))
        chat_ch = SimpleNamespace(id=5002, name="chat", send=AsyncMock(return_value=SimpleNamespace(id=9102)))
        fake_client = SimpleNamespace(
            user=SimpleNamespace(id=999),
            get_channel=lambda cid: notify_ch if cid == 5001 else (chat_ch if cid == 5002 else None),
        )
        ok, _ = await dispatch_proactive_to_discord(
            fake_client,
            db,
            ProactiveMessageEvent(
                rule_id=1, rule_name="微休息", content="站起來看遠方 20 秒吧",
                notification_id=77, message_id=55, persona_id=1, chat_push=True,
            ),
        )
        assert ok is True
        chat_meta = lookup_message_reply_meta("9102")
        assert chat_meta is not None and chat_meta["notification_id"] == 77

    # Simulate user replying to message 9102 in #chat
    captured: dict[str, Any] = {}

    async def _fake_run_sync(db_conn: Any, **kwargs: Any) -> Any:
        captured.update(kwargs)
        return SimpleNamespace(
            reply="太棒了", bubbles=["太棒了"], transaction_drafts=[],
            assistant_message_id=123, persona_id=1, attachments=[],
        )

    class _DummyTyping:
        async def __aenter__(self) -> None:
            return None

        async def __aexit__(self, *args: object) -> None:
            return None

    ref_msg = SimpleNamespace(
        id=9102, content="站起來看遠方 20 秒吧", author=SimpleNamespace(id=999, display_name="Bot"),
        created_at=datetime(2026, 12, 30, 7, 0, tzinfo=UTC), attachments=[], stickers=[],
    )
    msg_ch = SimpleNamespace(id=5002, type="text", typing=lambda: _DummyTyping(), send=AsyncMock())
    incoming_msg = SimpleNamespace(
        author=SimpleNamespace(id=1001), content="看完了 👍", mentions=[], attachments=[],
        channel=msg_ch, reference=SimpleNamespace(message_id=9102, resolved=ref_msg),
        reply=AsyncMock(return_value=SimpleNamespace(id=9901)),
    )
    with patch("app.channels.discord.message_handler.run_agent_chat_sync", side_effect=_fake_run_sync):
        await handle_discord_message(SimpleNamespace(user=SimpleNamespace(id=999)), incoming_msg)

    assert "通知 #77：「站起來看遠方 20 秒吧」]\n看完了 👍" in str(captured.get("user_message", ""))
