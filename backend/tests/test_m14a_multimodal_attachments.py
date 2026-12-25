"""End-to-end M14A multimodal attachments, Option C vision bridge, cleanup, reports & Discord tests."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import pytest_asyncio
from app.agent.attachments import (
    extract_pdf_payload,
    get_attachment_by_id,
    purge_expired_attachments,
    resolve_attachment_disk_path,
    save_uploaded_attachment,
    set_attachments_dir_override,
)
from app.agent.loop import run_agent_chat_sync
from app.agent.tools import dispatch_agent_tool
from app.channels.discord.config import DiscordConfigUpdate, update_discord_config
from app.channels.discord.message_handler import handle_discord_message
from app.core.database import get_db_connection, init_db, set_db_path_override
from app.llm.base import (
    LLMChunk,
    LLMConfigurationError,
    LLMResponse,
    Message,
    serialize_messages,
)
from app.llm.factory import set_llm_client_override, set_role_llm_client_override
from app.llm.roles import update_model_roles_config
from app.main import app
from app.reports.aggregator import aggregate_monthly_metrics
from httpx import ASGITransport, AsyncClient
from PIL import Image
from pypdf import PdfWriter
from pypdf.generic import (
    ArrayObject,
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
    NumberObject,
)


def _make_jpeg_bytes(width: int = 400, height: int = 300, *, exif_orientation: int | None = None) -> bytes:
    img = Image.new("RGB", (width, height), color=(210, 80, 40))
    buf = BytesIO()
    if exif_orientation is not None:
        exif = img.getexif()
        exif[274] = exif_orientation
        img.save(buf, format="JPEG", exif=exif.tobytes())
    else:
        img.save(buf, format="JPEG")
    return buf.getvalue()


def _make_text_pdf_bytes(text: str) -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    font_ref = writer._add_object(font)
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})})
    safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = DecodedStreamObject()
    stream.set_data(f"BT /F1 12 Tf 72 720 Td ({safe}) Tj ET".encode("latin-1"))
    page[NameObject("/Contents")] = writer._add_object(stream)
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


def _make_scanned_image_pdf_bytes() -> bytes:
    jpeg_bytes = _make_jpeg_bytes(200, 120)
    writer = PdfWriter()
    page = writer.add_blank_page(width=200, height=120)
    xobj = DecodedStreamObject()
    xobj[NameObject("/Type")] = NameObject("/XObject")
    xobj[NameObject("/Subtype")] = NameObject("/Image")
    xobj[NameObject("/Width")] = NumberObject(200)
    xobj[NameObject("/Height")] = NumberObject(120)
    xobj[NameObject("/ColorSpace")] = NameObject("/DeviceRGB")
    xobj[NameObject("/BitsPerComponent")] = NumberObject(8)
    xobj[NameObject("/Filter")] = NameObject("/DCTDecode")
    xobj._data = jpeg_bytes
    xobj_ref = writer._add_object(xobj)
    page[NameObject("/Resources")] = DictionaryObject(
        {
            NameObject("/XObject"): DictionaryObject({NameObject("/Im0"): xobj_ref}),
            NameObject("/ProcSet"): ArrayObject([NameObject("/PDF"), NameObject("/ImageC")]),
        }
    )
    content = DecodedStreamObject()
    content.set_data(b"q 200 0 0 120 0 0 cm /Im0 Do Q")
    page[NameObject("/Contents")] = writer._add_object(content)
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


class _RecordingMockLLM:
    def __init__(self, reply: str, *, fail_400_on_multimodal_tools: bool = False) -> None:
        self.reply = reply
        self.fail_400_on_multimodal_tools = fail_400_on_multimodal_tools
        self.calls: list[dict[str, Any]] = []

    async def chat(
        self,
        messages: Sequence[dict[str, Any] | Message],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        serialized = serialize_messages(messages)
        self.calls.append({"messages": serialized, "tools": tools, "temperature": temperature})
        has_image = any(
            isinstance(m.get("content"), list)
            and any(p.get("type") == "image_url" for p in m["content"] if isinstance(p, dict))
            for m in serialized
        )
        if self.fail_400_on_multimodal_tools and has_image and tools:
            raise LLMConfigurationError("OpenAI SDK error: Error code: 400 - image_url with tools unsupported")
        return LLMResponse(content=self.reply, model="mock-model")

    async def stream_chat(
        self,
        messages: Sequence[dict[str, Any] | Message],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[LLMChunk]:
        resp = await self.chat(messages, tools=tools, temperature=temperature)
        yield LLMChunk(delta_text=resp.content, finish_reason="stop")

    async def test_connection(self) -> tuple[bool, str]:
        return True, "ok"


@pytest_asyncio.fixture
async def isolated_env(tmp_path: Path) -> AsyncIterator[Path]:
    db_file = tmp_path / "m14a_test.db"
    att_dir = tmp_path / "attachments"
    set_db_path_override(db_file)
    set_attachments_dir_override(att_dir)
    set_llm_client_override(None)
    await init_db(db_file)
    try:
        yield tmp_path
    finally:
        set_llm_client_override(None)
        set_attachments_dir_override(None)
        set_db_path_override(None)


@pytest.mark.asyncio
async def test_image_exif_transpose_resize_and_pdf_hybrid_extract(isolated_env: Path) -> None:
    """Pillow EXIF-transposes and downscales to <= 1600px; pypdf extracts text & scanned images."""
    rotated_bytes = _make_jpeg_bytes(2400, 1200, exif_orientation=6)
    async with get_db_connection() as db:
        img_att = await save_uploaded_attachment(
            db, filename="receipt_vertical.jpg", raw_bytes=rotated_bytes, content_type="image/jpeg"
        )
        disk_img = resolve_attachment_disk_path(img_att.storage_path)
        assert disk_img.exists()
        with Image.open(disk_img) as saved_img:
            w, h = saved_img.size
            assert h > w, "EXIF orientation=6 should transpose landscape 2400x1200 into portrait"
            assert max(w, h) <= 1600

        text_pdf = _make_text_pdf_bytes(
            "Quarterly Financial Statement 2026: Total Revenue 98000 TWD, Operating Expenses 42000 TWD."
        )
        pdf_att = await save_uploaded_attachment(
            db, filename="statement.pdf", raw_bytes=text_pdf, content_type="application/pdf"
        )
        text_payload = extract_pdf_payload(resolve_attachment_disk_path(pdf_att.storage_path))
        assert "Quarterly Financial Statement 2026" in text_payload.text
        assert text_payload.scanned_images_b64 == []

        scan_pdf = _make_scanned_image_pdf_bytes()
        scan_att = await save_uploaded_attachment(
            db, filename="scanned_receipt.pdf", raw_bytes=scan_pdf, content_type="application/pdf"
        )
        scan_payload = extract_pdf_payload(resolve_attachment_disk_path(scan_att.storage_path))
        assert len(scan_payload.scanned_images_b64) == 1
        assert scan_payload.scanned_images_b64[0].startswith("data:image/jpeg;base64,")


@pytest.mark.asyncio
async def test_option_c_distinct_vision_and_chat_models(isolated_env: Path) -> None:
    """When vision != chat model, Vision runs tools=None, tags category/text, then Chat replies with tools."""
    vision_mock = _RecordingMockLLM(
        "[CATEGORY: receipt_invoice]\n商家：一蘭拉麵\n日期：2026-12-20\n品項：天然豚骨拉麵 280 TWD\n總計：280 TWD"
    )
    chat_mock = _RecordingMockLLM("看到你的拉麵發票囉，這就幫你整理！")

    async with get_db_connection() as db:
        await update_model_roles_config(db, {"vision": {"provider_id": None, "model": "wasat-vision"}})
        att = await save_uploaded_attachment(
            db, filename="ramen.jpg", raw_bytes=_make_jpeg_bytes(), content_type="image/jpeg"
        )
        set_role_llm_client_override("vision", vision_mock)
        set_role_llm_client_override("chat", chat_mock)

        resp = await run_agent_chat_sync(db, user_message="", channel="main", attachment_ids=[att.id])
        assert "拉麵" in resp.reply
        assert len(vision_mock.calls) == 1
        assert vision_mock.calls[0]["tools"] is None
        assert len(chat_mock.calls) == 1
        assert chat_mock.calls[0]["tools"] is not None
        chat_user_msg = chat_mock.calls[0]["messages"][-1]["content"]
        assert isinstance(chat_user_msg, str)
        assert "一蘭拉麵" in chat_user_msg

        refreshed = await get_attachment_by_id(db, att.id)
        assert refreshed is not None
        assert refreshed.file_category == "receipt_invoice"
        assert refreshed.extracted_text is not None
        assert "一蘭拉麵" in refreshed.extracted_text
        assert "[CATEGORY:" not in refreshed.extracted_text


@pytest.mark.asyncio
async def test_option_c_fast_path_and_http_400_fallback(isolated_env: Path) -> None:
    """Same model uses Fast Path content_parts; HTTP 400 downgrades gracefully to two-stage."""
    fast_mock = _RecordingMockLLM("直連讀圖成功！")
    async with get_db_connection() as db:
        att = await save_uploaded_attachment(
            db, filename="cat.jpg", raw_bytes=_make_jpeg_bytes(), content_type="image/jpeg"
        )
        set_llm_client_override(fast_mock)
        resp = await run_agent_chat_sync(db, user_message="這是什麼", attachment_ids=[att.id])
        assert resp.reply == "直連讀圖成功！"
        assert len(fast_mock.calls) == 1
        sent_content = fast_mock.calls[0]["messages"][-1]["content"]
        assert isinstance(sent_content, list)
        assert any(p.get("type") == "image_url" for p in sent_content)

        # Now test HTTP 400 fallback when model rejects multimodal + tools simultaneously
        fallback_mock = _RecordingMockLLM(
            "[CATEGORY: personal_photo]\n畫面中是一隻橘貓。",
            fail_400_on_multimodal_tools=True,
        )
        att2 = await save_uploaded_attachment(
            db, filename="orange_cat.jpg", raw_bytes=_make_jpeg_bytes(), content_type="image/jpeg"
        )
        set_llm_client_override(fallback_mock)
        resp2 = await run_agent_chat_sync(db, user_message="看看這張", attachment_ids=[att2.id])
        assert "LLM 設定錯誤" not in resp2.reply
        # Call 1: Fast Path 400; Call 2: Vision tools=None; Call 3: Chat plain-text + tools
        assert len(fallback_mock.calls) == 3
        assert fallback_mock.calls[1]["tools"] is None
        assert isinstance(fallback_mock.calls[2]["messages"][-1]["content"], str)


@pytest.mark.asyncio
async def test_batched_large_pdf_chunks_bypass_4_file_limit(isolated_env: Path) -> None:
    """Same batch_group_id allows up to 10 PDF chunks and merges them ordered by page_range."""
    chat_mock = _RecordingMockLLM("我已經完整閱讀完這 5 批 PDF 文件囉！")
    async with get_db_connection() as db:
        set_llm_client_override(chat_mock)
        chunk_ids: list[int] = []
        for idx in range(1, 6):
            pr = f"{(idx - 1) * 10 + 1}-{idx * 10}"
            pdf_bytes = _make_text_pdf_bytes(
                f"Chapter {idx} content for pages {pr}: detailed study summary number {idx} with enough text."
            )
            saved = await save_uploaded_attachment(
                db,
                filename=f"thesis_p{pr}.pdf",
                raw_bytes=pdf_bytes,
                content_type="application/pdf",
                batch_group_id="batch-thesis-01",
                chunk_index=idx,
                chunk_total=5,
                page_range=pr,
            )
            chunk_ids.append(saved.id)

        resp = await run_agent_chat_sync(db, user_message="幫我整理重點", attachment_ids=chunk_ids)
        assert "5 批" in resp.reply
        final_user_text = chat_mock.calls[0]["messages"][-1]["content"]
        assert "第 1-10 頁" in final_user_text
        assert "第 41-50 頁" in final_user_text

        # Exceeding unified 10-attachment per-turn limit must raise ValueError with Chinese detail
        too_many_ids = [
            (await save_uploaded_attachment(db, filename=f"img{i}.jpg", raw_bytes=_make_jpeg_bytes())).id
            for i in range(11)
        ]
        with pytest.raises(ValueError, match="最多可附加 10 個檔案"):
            await run_agent_chat_sync(db, user_message="too many", attachment_ids=too_many_ids)


@pytest.mark.asyncio
async def test_retention_cleanup_pin_protection_api_tools_and_monthly_report(isolated_env: Path) -> None:
    """Expired unpinned files purge physical data -> 410 while preserving extracted_text; pinned survive."""
    old_dt = datetime.now(UTC) - timedelta(days=35)
    month_str = old_dt.strftime("%Y-%m")

    async with get_db_connection() as db:
        unpinned = await save_uploaded_attachment(
            db, filename="old_receipt.jpg", raw_bytes=_make_jpeg_bytes(), now_utc=old_dt
        )
        pinned = await save_uploaded_attachment(
            db, filename="lease_contract.pdf", raw_bytes=_make_text_pdf_bytes("Lease contract " * 8), now_utc=old_dt
        )
        await db.execute(
            "UPDATE message_attachments SET extracted_text = ?, file_category = 'receipt_invoice' WHERE id = ?",
            ("保留的發票文字摘錄：咖啡 120 TWD", unpinned.id),
        )
        await db.commit()

        # Pin via Agent tool + verify category override
        pin_res = await dispatch_agent_tool(
            db,
            "pin_attachment",
            {"attachment_id": pinned.id, "pinned": True, "reason": "租屋合約", "file_category": "document_study"},
        )
        assert pin_res.data["ok"] is True
        assert pin_res.data["is_pinned"] is True

        # Check monthly report aggregation BEFORE cleanup
        metrics = await aggregate_monthly_metrics(db, month_str)
        assert metrics.attachments is not None
        assert metrics.attachments["total_count"] == 2
        assert metrics.attachments["pinned_count"] == 1
        assert metrics.attachments["unpinned_count"] == 1
        assert metrics.attachments["by_category"]["receipt_invoice"] == 1
        assert len(metrics.attachments["unpinned_candidates"]) == 1
        assert metrics.attachments["unpinned_candidates"][0]["filename"] == "old_receipt.jpg"

        # Run 30-day expiration cleanup
        purge_res = await purge_expired_attachments(db)
        assert purge_res["purged_count"] == 1
        assert purge_res["freed_bytes"] > 0

        unpinned_after = await get_attachment_by_id(db, unpinned.id)
        pinned_after = await get_attachment_by_id(db, pinned.id)
        assert unpinned_after is not None and unpinned_after.file_deleted_at is not None
        assert unpinned_after.extracted_text == "保留的發票文字摘錄：咖啡 120 TWD"
        assert not resolve_attachment_disk_path(unpinned_after.storage_path).exists()
        assert pinned_after is not None and pinned_after.file_deleted_at is None
        assert resolve_attachment_disk_path(pinned_after.storage_path).exists()

    # Verify REST endpoints: 410 Gone for purged, 200 OK for pinned, PATCH updates metadata
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_gone = await client.get(f"/api/v1/agent/attachments/{unpinned.id}/file")
        assert r_gone.status_code == 410
        r_ok = await client.get(f"/api/v1/agent/attachments/{pinned.id}/file")
        assert r_ok.status_code == 200
        r_patch = await client.patch(
            f"/api/v1/agent/attachments/{unpinned.id}",
            json={"is_pinned": True, "file_category": "screenshot_ui", "pin_reason": "補釘選"},
        )
        assert r_patch.status_code == 200
        assert r_patch.json()["is_pinned"] is True
        assert r_patch.json()["file_category"] == "screenshot_ui"


@pytest.mark.asyncio
async def test_discord_image_only_message_accepted_and_replied(isolated_env: Path) -> None:
    """Discord message with empty text + image attachment must be saved and processed by Agent."""
    chat_mock = _RecordingMockLLM("收到你在 Discord 拍的圖片啦！")
    set_llm_client_override(chat_mock)

    async with get_db_connection() as db:
        await update_discord_config(
            db,
            DiscordConfigUpdate(
                enabled=True,
                allowed_user_id="123456",
                chat_channel_id="999001",
                notify_channel_id="999002",
            ),
        )

    replies: list[str] = []

    class _TypingCtx:
        async def __aenter__(self) -> None:
            return None

        async def __aexit__(self, *_args: object) -> None:
            return None

    class _FakeChannel:
        id = 999001
        type = "text"

        def typing(self) -> _TypingCtx:
            return _TypingCtx()

        async def send(self, content: str = "", **_kw: Any) -> SimpleNamespace:
            replies.append(content)
            return SimpleNamespace(id=77702)

    class _FakeAttachment:
        filename = "lunch_receipt.jpg"
        content_type = "image/jpeg"

        def __init__(self, payload: bytes) -> None:
            self._payload = payload
            self.size = len(payload)

        async def read(self) -> bytes:
            return self._payload

    class _FakeMessage:
        def __init__(self) -> None:
            self.content = ""
            self.author = SimpleNamespace(id=123456)
            self.channel = _FakeChannel()
            self.mentions: list[Any] = []
            self.attachments = [_FakeAttachment(_make_jpeg_bytes())]

        async def reply(self, content: str = "", **_kw: Any) -> SimpleNamespace:
            replies.append(content)
            return SimpleNamespace(id=77701)

    fake_client = SimpleNamespace(user=SimpleNamespace(id=999999))
    await handle_discord_message(fake_client, _FakeMessage())

    assert replies and "Discord 拍的圖片" in replies[0]
    assert len(chat_mock.calls) == 1
