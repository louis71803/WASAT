"""M15C-Iki-3 tests: send_attachment tool, SSE/DB shared refs, purged guard, and Discord file send."""

from __future__ import annotations

import io
import json
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from app.agent.attachment_tools import execute_send_attachment
from app.agent.attachments import (
    bind_attachments_to_message,
    save_uploaded_attachment,
    set_attachments_dir_override,
)
from app.agent.loop import stream_agent_chat
from app.agent.schemas import AttachmentSummary, ChatResponse
from app.agent.tool_definitions import (
    AGENT_TOOLS_SCHEMA,
    TOOL_NAME_TO_DOMAIN,
    TOOLS_BY_DOMAIN,
)
from app.channels.discord.config import DiscordRuntimeConfig
from app.channels.discord.message_handler import handle_discord_message
from app.core.database import get_db_connection, init_db, set_db_path_override
from app.llm.base import LLMClient, LLMResponse, ToolCall
from app.llm.factory import set_llm_client_override
from app.main import app
from fastapi.testclient import TestClient
from PIL import Image


def _make_jpeg_bytes(color: tuple[int, int, int] = (217, 119, 87)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=color).save(buf, format="JPEG")
    return buf.getvalue()


class _ScriptedLLM(LLMClient):
    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = list(responses)
        self.calls = 0

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        del messages, tools, temperature
        self.calls += 1
        return self._responses.pop(0)

    async def health_check(self) -> tuple[bool, str]:
        return True, "ok"


@pytest.fixture
def isolated_env(tmp_path: Path) -> Iterator[Path]:
    db_path = tmp_path / "m15c_iki3_test.db"
    att_dir = tmp_path / "attachments"
    set_db_path_override(db_path)
    set_attachments_dir_override(att_dir)
    set_llm_client_override(None)
    try:
        yield db_path
    finally:
        set_llm_client_override(None)
        set_attachments_dir_override(None)
        set_db_path_override(None)


def test_send_attachment_registered_in_attachment_domain() -> None:
    """Verify send_attachment is registered in attachment domain and full schema."""
    att_names = [str(s["function"]["name"]) for s in TOOLS_BY_DOMAIN["attachment"]]
    all_names = [str(s["function"]["name"]) for s in AGENT_TOOLS_SCHEMA]
    assert "send_attachment" in att_names
    assert "send_attachment" in all_names
    assert TOOL_NAME_TO_DOMAIN["send_attachment"] == "attachment"


@pytest.mark.asyncio
async def test_send_attachment_sse_persistence_and_user_ownership_preserved(
    isolated_env: Path,
) -> None:
    """Calling send_attachment emits SSE assistant_attachments & persists refs without clobbering user message."""
    await init_db(isolated_env)

    async with get_db_connection(isolated_env) as db:
        conv_cur = await db.execute(
            "INSERT INTO conversations (title, channel) VALUES ('收據測試', 'main')"
        )
        conv_id = int(conv_cur.lastrowid or 1)
        user_cur = await db.execute(
            "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', '這張是我的午餐收據')",
            (conv_id,),
        )
        orig_user_msg_id = int(user_cur.lastrowid or 1)
        await db.commit()

        saved = await save_uploaded_attachment(
            db,
            filename="lunch_receipt.jpg",
            raw_bytes=_make_jpeg_bytes(),
            content_type="image/jpeg",
            conversation_id=conv_id,
        )
        await bind_attachments_to_message(db, [saved.id], conv_id, orig_user_msg_id)

        mock_llm = _ScriptedLLM([
            LLMResponse(
                content="",
                tool_calls=[
                    ToolCall(
                        id="tc_send_1",
                        name="send_attachment",
                        arguments_json=json.dumps(
                            {"attachment_id": saved.id, "caption": "午餐收據原圖"},
                            ensure_ascii=False,
                        ),
                    )
                ],
            ),
            LLMResponse(content="找到囉！這張就是你之前上傳的午餐收據～"),
        ])
        set_llm_client_override(mock_llm)

        events: list[tuple[str, dict[str, Any]]] = []
        async for raw_frame in stream_agent_chat(
            db,
            user_message="幫我把剛剛的午餐收據傳給我看看",
            conversation_id=conv_id,
            channel="main",
        ):
            lines = [ln for ln in raw_frame.strip().split("\n") if ln]
            ev_type = lines[0].replace("event: ", "").strip()
            payload = json.loads(lines[1].replace("data: ", ""))
            events.append((ev_type, payload))

    event_names = [name for name, _ in events]
    assert "assistant_attachments" in event_names
    assert "done" in event_names
    assert event_names.index("assistant_attachments") < event_names.index("done")

    tool_res = next(p for n, p in events if n == "tool_result" and p["tool_name"] == "send_attachment")
    assert tool_res["result"]["ok"] is True
    assert tool_res["result"]["shared_attachment_id"] == saved.id

    asst_att_ev = next(p for n, p in events if n == "assistant_attachments")
    assert len(asst_att_ev["attachments"]) == 1
    assert asst_att_ev["attachments"][0]["id"] == saved.id
    assert asst_att_ev["attachments"][0]["file_url"] == f"/api/v1/agent/attachments/{saved.id}/file"

    done_ev = next(p for n, p in events if n == "done")
    assert len(done_ev["attachments"]) == 1
    assert done_ev["attachments"][0]["id"] == saved.id

    # Verify reload via REST GET /api/v1/agent/conversations/{id}
    with TestClient(app) as client:
        res = client.get(f"/api/v1/agent/conversations/{conv_id}")
        assert res.status_code == 200
        body = res.json()

    msgs = body["messages"]
    orig_user_msg = next(m for m in msgs if m["id"] == orig_user_msg_id)
    asst_msg = next(m for m in msgs if m["role"] == "assistant" and "午餐收據" in m["content"])
    assert [a["id"] for a in orig_user_msg["attachments"]] == [saved.id]
    assert [a["id"] for a in asst_msg["attachments"]] == [saved.id]
    assert asst_msg["attachments"][0]["file_url"] == f"/api/v1/agent/attachments/{saved.id}/file"


@pytest.mark.asyncio
async def test_send_attachment_purged_file_returns_friendly_error(isolated_env: Path) -> None:
    """Purged (>30d deleted) attachment returns ok=False with original_file_purged and extracted_text."""
    await init_db(isolated_env)

    async with get_db_connection(isolated_env) as db:
        saved = await save_uploaded_attachment(
            db,
            filename="old_invoice.jpg",
            raw_bytes=_make_jpeg_bytes((120, 140, 160)),
            content_type="image/jpeg",
        )
        await db.execute(
            "UPDATE message_attachments SET file_deleted_at = '2026-01-01T00:00:00Z', extracted_text = ? WHERE id = ?",
            ("全家便利商店 95 元", saved.id),
        )
        await db.commit()

        result = await execute_send_attachment(db, {"attachment_id": saved.id})
        assert result["ok"] is False
        assert result["reason"] == "original_file_purged"
        assert "全家便利商店 95 元" in str(result["extracted_text"])


@pytest.mark.asyncio
async def test_discord_handler_sends_shared_attachment_via_discord_file(isolated_env: Path) -> None:
    """When run_agent_chat_sync returns attachments, Discord handler delivers them via discord.File."""
    await init_db(isolated_env)

    async with get_db_connection(isolated_env) as db:
        saved = await save_uploaded_attachment(
            db,
            filename="receipt_share.jpg",
            raw_bytes=_make_jpeg_bytes((79, 138, 110)),
            content_type="image/jpeg",
        )

    class _FakeTyping:
        async def __aenter__(self) -> None:
            return None

        async def __aexit__(self, *args: object) -> None:
            return None

    sent_files: list[Any] = []

    class _FakeChannel:
        id = 123456
        type = "text"

        def typing(self) -> _FakeTyping:
            return _FakeTyping()

        async def send(self, content: str | None = None, **kwargs: Any) -> Any:
            if "file" in kwargs:
                sent_files.append(kwargs["file"])
            return SimpleNamespace(id=9991)

    channel = _FakeChannel()
    fake_msg = SimpleNamespace(
        author=SimpleNamespace(id=42),
        channel=channel,
        mentions=[],
        content="傳收據給我看",
        attachments=[],
        reply=AsyncMock(return_value=SimpleNamespace(id=9990)),
    )
    fake_client = SimpleNamespace(user=SimpleNamespace(id=1))

    mock_resp = ChatResponse(
        conversation_id=1,
        reply="已把收據傳給你囉！",
        bubbles=["已把收據傳給你囉！"],
        assistant_message_id=10,
        steps_used=2,
        attachments=[AttachmentSummary(**saved.model_dump())],
    )
    cfg = DiscordRuntimeConfig(
        enabled=True,
        bot_token="mock-token",
        allowed_user_id="42",
        chat_channel_id="123456",
        notify_channel_id="",
    )

    with (
        patch("app.channels.discord.message_handler.get_discord_runtime_config", AsyncMock(return_value=cfg)),
        patch("app.channels.discord.message_handler.run_agent_chat_sync", AsyncMock(return_value=mock_resp)),
    ):
        await handle_discord_message(fake_client, fake_msg)

    assert len(sent_files) == 1
    assert getattr(sent_files[0], "filename", "") == "receipt_share.jpg"
