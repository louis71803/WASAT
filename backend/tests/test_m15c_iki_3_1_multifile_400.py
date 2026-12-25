"""M15C-Iki-3.1 hotfix regression tests: 10-file limit, 6-image batching, 24k budget, and 400 copy."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
import pytest_asyncio
from app.agent.attachments import save_uploaded_attachment, set_attachments_dir_override
from app.agent.loop import run_agent_chat_sync
from app.agent.schemas import MAX_USER_MESSAGE_CHARS
from app.agent.vision_bridge import (
    MAX_COMBINED_ATTACHMENT_CHARS,
    TRUNCATION_NOTICE,
    apply_attachment_text_budget,
    prepare_multimodal_turn,
)
from app.core.database import get_db_connection, init_db, set_db_path_override
from app.llm.base import (
    LLMChunk,
    LLMConfigurationError,
    LLMResponse,
    Message,
    serialize_messages,
)
from app.llm.factory import set_llm_client_override
from app.main import app
from httpx import ASGITransport, AsyncClient
from PIL import Image
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject


def _jpeg_bytes() -> bytes:
    img = Image.new("RGB", (120, 90), color=(90, 140, 200))
    buf = BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def _text_pdf_bytes(lines: list[str]) -> bytes:
    writer = PdfWriter()
    for text in lines:
        page = writer.add_blank_page(width=612, height=792)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        font_ref = writer._add_object(font)
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})}
        )
        safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 10 Tf 36 750 Td ({safe}) Tj ET".encode("latin-1"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


class _BatchTrackingMockLLM:
    def __init__(self, *, fail_context_400: bool = False) -> None:
        self.fail_context_400 = fail_context_400
        self.vision_batch_sizes: list[int] = []
        self.chat_calls: list[dict[str, Any]] = []

    async def chat(
        self,
        messages: Sequence[dict[str, Any] | Message],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        serialized = serialize_messages(messages)
        if self.fail_context_400:
            raise LLMConfigurationError(
                "OpenAI SDK error: Error code: 400 - {'error': {'code': 'context_length_exceeded'}}"
            )
        user_content = serialized[-1].get("content")
        if tools is None and isinstance(user_content, list):
            img_count = sum(1 for p in user_content if isinstance(p, dict) and p.get("type") == "image_url")
            self.vision_batch_sizes.append(img_count)
            labels = [
                str(p.get("text", ""))
                for p in user_content
                if isinstance(p, dict) and p.get("type") == "text"
            ]
            blocks: list[str] = []
            for lbl in labels:
                if "[IMAGE #" in lbl:
                    tag = lbl.split("]")[0] + "]"
                    blocks.append(f"{tag}\n[CATEGORY: screenshot_ui]\n辨識摘要：{lbl}")
            return LLMResponse(content="\n\n".join(blocks), model="mock-same-model")
        self.chat_calls.append({"messages": serialized, "tools": tools, "temperature": temperature})
        return LLMResponse(content="多檔閱讀完成！", model="mock-same-model")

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
    db_file = tmp_path / "m15c_iki_3_1.db"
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
async def test_six_images_bypass_fast_path_and_batch_4_plus_2(isolated_env: Path) -> None:
    """Sending 6 images in one turn must not 400 and must split into 4+2 vision batches."""
    mock_llm = _BatchTrackingMockLLM()
    set_llm_client_override(mock_llm)

    async with get_db_connection() as db:
        ids = [
            (await save_uploaded_attachment(db, filename=f"shot_{i}.jpg", raw_bytes=_jpeg_bytes())).id
            for i in range(1, 7)
        ]

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            "/api/v1/agent/chat",
            json={"message": "幫我看這六張截圖", "stream": False, "attachment_ids": ids},
        )
    assert res.status_code == 200
    assert res.json()["reply"] == "多檔閱讀完成！"
    assert mock_llm.vision_batch_sizes == [4, 2]
    assert len(mock_llm.chat_calls) == 1
    assert isinstance(mock_llm.chat_calls[0]["messages"][-1]["content"], str)


@pytest.mark.asyncio
async def test_mixed_3_pdf_chunks_and_2_images_allowed(isolated_env: Path) -> None:
    """Mixing 3 batched PDF chunks + 2 images (5 total) must pass validation and complete."""
    mock_llm = _BatchTrackingMockLLM()
    set_llm_client_override(mock_llm)

    async with get_db_connection() as db:
        att_ids: list[int] = []
        for idx in range(1, 4):
            pr = f"{(idx - 1) * 10 + 1}-{idx * 10}"
            pdf_bytes = _text_pdf_bytes([f"Mixed PDF chunk {idx} pages {pr}: " + ("important note " * 6)])
            saved = await save_uploaded_attachment(
                db,
                filename=f"report_p{pr}.pdf",
                raw_bytes=pdf_bytes,
                content_type="application/pdf",
                batch_group_id="grp-mixed-01",
                chunk_index=idx,
                chunk_total=3,
                page_range=pr,
            )
            att_ids.append(saved.id)
        for idx in range(1, 3):
            saved_img = await save_uploaded_attachment(
                db, filename=f"receipt_{idx}.jpg", raw_bytes=_jpeg_bytes(), content_type="image/jpeg"
            )
            att_ids.append(saved_img.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            "/api/v1/agent/chat",
            json={"message": "一起整理 PDF 跟圖片", "stream": False, "attachment_ids": att_ids},
        )
    assert res.status_code == 200
    assert mock_llm.vision_batch_sizes == [2]
    final_prompt = mock_llm.chat_calls[0]["messages"][-1]["content"]
    assert "Mixed PDF chunk 1" in final_prompt
    assert "Mixed PDF chunk 3" in final_prompt
    assert "receipt_1.jpg" in final_prompt


@pytest.mark.asyncio
async def test_eleven_attachments_and_message_length_return_clear_chinese_400(isolated_env: Path) -> None:
    """11 attachments return HTTP 400 with Chinese detail; long notes <=50k pass, >50k return 400."""
    mock_llm = _BatchTrackingMockLLM()
    set_llm_client_override(mock_llm)

    async with get_db_connection() as db:
        eleven_ids = [
            (await save_uploaded_attachment(db, filename=f"pic_{i}.jpg", raw_bytes=_jpeg_bytes())).id
            for i in range(11)
        ]

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_over = await client.post(
            "/api/v1/agent/chat",
            json={"message": "11 張圖", "stream": False, "attachment_ids": eleven_ids},
        )
        assert r_over.status_code == 400
        assert "單輪最多可附加 10 個檔案" in r_over.json()["detail"]

        r_long_ok = await client.post(
            "/api/v1/agent/chat",
            json={"message": "筆記內容" * 2500, "stream": False},
        )
        assert r_long_ok.status_code == 200

        r_too_long = await client.post(
            "/api/v1/agent/chat",
            json={"message": "字" * (MAX_USER_MESSAGE_CHARS + 1), "stream": False},
        )
        assert r_too_long.status_code == 400
        assert "50,000" in r_too_long.json()["detail"]


@pytest.mark.asyncio
async def test_combined_large_pdfs_fair_budget_truncation(isolated_env: Path) -> None:
    """Combined large PDF notes exceeding 24,000 chars are fairly truncated within budget."""
    unit_notes = [f"=== 文件 doc_{i}.pdf ===\n" + ("A" * 11_000) for i in range(1, 4)]
    budgeted = apply_attachment_text_budget(unit_notes)
    joined_unit = "\n\n".join(budgeted)
    assert len(joined_unit) <= MAX_COMBINED_ATTACHMENT_CHARS
    assert all(TRUNCATION_NOTICE.strip() in n for n in budgeted)

    async with get_db_connection() as db:
        pdfs = []
        for idx in range(1, 4):
            pages = [f"Doc{idx}-Page{p}: " + ("SummaryToken " * 65) for p in range(1, 15)]
            saved = await save_uploaded_attachment(
                db, filename=f"big_{idx}.pdf", raw_bytes=_text_pdf_bytes(pages), content_type="application/pdf"
            )
            pdfs.append(saved)
        prepared = await prepare_multimodal_turn(db, "請比較三份大文件", pdfs)

    notes_section = prepared.augmented_user_text.split("## 本輪附件解析與視覺筆記", maxsplit=1)[1]
    assert len(notes_section) <= MAX_COMBINED_ATTACHMENT_CHARS + 80
    assert TRUNCATION_NOTICE.strip() in notes_section
    assert "big_1.pdf" in notes_section and "big_3.pdf" in notes_section


@pytest.mark.asyncio
async def test_upstream_llm_400_context_overflow_shows_friendly_chinese(isolated_env: Path) -> None:
    """Upstream LLM HTTP 400 / context overflow converts into friendly Chinese copy."""
    set_llm_client_override(_BatchTrackingMockLLM(fail_context_400=True))
    async with get_db_connection() as db:
        resp = await run_agent_chat_sync(db, user_message="測試超長上下文")
    assert "超過目前模型的單次上限" in resp.reply
    assert "OpenAI SDK error" not in resp.reply
