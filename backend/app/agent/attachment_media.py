"""Pure media utilities for M14A attachments: Pillow EXIF/resize and pypdf hybrid extraction."""

from __future__ import annotations

import base64
import logging
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError
from pypdf import PdfReader
from pypdf.errors import PdfReadError

logger = logging.getLogger("agent.attachment_media")

FILE_CATEGORIES: tuple[str, ...] = (
    "receipt_invoice",
    "schedule_poster",
    "document_study",
    "screenshot_ui",
    "personal_photo",
    "other",
)
FILE_CATEGORY_SET = frozenset(FILE_CATEGORIES)

IMAGE_MIME_TYPES = frozenset({"image/jpeg", "image/png", "image/webp", "image/gif"})
PDF_MIME_TYPES = frozenset({"application/pdf"})

IMAGE_EXT_TO_MIME: dict[str, str] = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
}

MAX_IMAGE_RAW_BYTES = 10 * 1024 * 1024
MAX_PDF_RAW_BYTES = 15 * 1024 * 1024
MAX_IMAGE_LONG_EDGE = 1600
JPEG_QUALITY = 85
MAX_PDF_PAGES = 20
MAX_PDF_CHARS = 15000
MIN_PDF_TEXT_CHARS = 50
MAX_SCANNED_PDF_IMAGES = 4


@dataclass(slots=True)
class PdfExtractedPayload:
    """Result of hybrid text + scanned-image PDF extraction."""

    text: str = ""
    page_count: int = 0
    truncated: bool = False
    scanned_images_b64: list[str] = field(default_factory=list)
    note: str = ""


def detect_attachment_kind(filename: str, content_type: str | None) -> tuple[str, str]:
    """Validate and classify an uploaded file into ('image'|'pdf', normalized_mime)."""
    mime = (content_type or "").split(";")[0].strip().lower()
    ext = Path(filename or "").suffix.lower()

    if mime in IMAGE_MIME_TYPES:
        return "image", mime
    if mime in PDF_MIME_TYPES:
        return "pdf", "application/pdf"
    if ext in IMAGE_EXT_TO_MIME:
        return "image", IMAGE_EXT_TO_MIME[ext]
    if ext == ".pdf":
        return "pdf", "application/pdf"

    raise ValueError(
        f"Unsupported attachment type '{mime or ext or 'unknown'}'. "
        "Supported formats: JPEG, PNG, WebP, GIF, and PDF."
    )


def guess_initial_category(kind: str, filename: str) -> str:
    """Return initial default file_category before Vision classification."""
    if kind == "pdf":
        return "document_study"
    _ = filename
    return "other"


def process_image_bytes(raw_bytes: bytes) -> tuple[bytes, str, str]:
    """EXIF-transpose, downscale to long edge <= 1600px, and encode as quality-85 JPEG."""
    if not raw_bytes:
        raise ValueError("Uploaded image is empty.")
    if len(raw_bytes) > MAX_IMAGE_RAW_BYTES:
        raise ValueError("Image exceeds the 10 MB upload limit.")

    try:
        with Image.open(BytesIO(raw_bytes)) as opened:
            img = ImageOps.exif_transpose(opened)
            if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
                rgba = img.convert("RGBA")
                bg = Image.new("RGB", rgba.size, (255, 255, 255))
                bg.paste(rgba, mask=rgba.split()[3])
                rgb_img = bg
            else:
                rgb_img = img.convert("RGB")

            if max(rgb_img.size) > MAX_IMAGE_LONG_EDGE:
                rgb_img.thumbnail((MAX_IMAGE_LONG_EDGE, MAX_IMAGE_LONG_EDGE), Image.Resampling.LANCZOS)

            buf = BytesIO()
            rgb_img.save(buf, format="JPEG", quality=JPEG_QUALITY, optimize=True)
            return buf.getvalue(), "image/jpeg", ".jpg"
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValueError(f"Invalid or corrupted image file: {exc}") from exc


def bytes_to_data_uri(data: bytes, mime_type: str = "image/jpeg") -> str:
    """Encode raw bytes into a data URI for OpenAI-compatible vision requests."""
    encoded = base64.b64encode(data).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


def encode_image_file_as_data_uri(file_path: Path, mime_type: str = "image/jpeg") -> str:
    """Read an image file from disk and return a base64 data URI."""
    return bytes_to_data_uri(file_path.read_bytes(), mime_type=mime_type)


def extract_pdf_payload(
    file_path: Path,
    *,
    max_pages: int = MAX_PDF_PAGES,
    max_chars: int = MAX_PDF_CHARS,
) -> PdfExtractedPayload:
    """Extract PDF text page-by-page; fallback to up to 4 embedded page images for scanned PDFs."""
    try:
        reader = PdfReader(str(file_path))
    except (PdfReadError, OSError, ValueError) as exc:
        return PdfExtractedPayload(note=f"無法解析此 PDF 檔案（{exc}）。")

    total_pages = len(reader.pages)
    if total_pages == 0:
        return PdfExtractedPayload(page_count=0, note="此 PDF 沒有任何頁面內容。")

    pages_to_read = min(total_pages, max_pages)
    truncated = total_pages > max_pages
    chunks: list[str] = []
    used_chars = 0

    for idx in range(pages_to_read):
        page_text = (reader.pages[idx].extract_text() or "").strip()
        if not page_text:
            continue
        remaining = max_chars - used_chars
        if remaining <= 0:
            truncated = True
            break
        if len(page_text) > remaining:
            chunks.append(page_text[:remaining])
            used_chars += remaining
            truncated = True
            break
        chunks.append(page_text)
        used_chars += len(page_text)

    combined = "\n\n".join(chunks).strip()
    if len(combined) >= MIN_PDF_TEXT_CHARS:
        if truncated:
            combined += (
                f"\n\n[注意：此 PDF 共 {total_pages} 頁，已截取前 {pages_to_read} 頁"
                f"（上限 {max_chars} 字），其餘內容已省略。]"
            )
        return PdfExtractedPayload(text=combined, page_count=total_pages, truncated=truncated)

    scanned_uris: list[str] = []
    for idx in range(pages_to_read):
        if len(scanned_uris) >= MAX_SCANNED_PDF_IMAGES:
            break
        try:
            page_images = list(reader.pages[idx].images)
        except Exception as exc:  # noqa: BLE001 — malformed PDF image streams vary across producers
            logger.debug("Skipping unreadable embedded image stream on PDF page %d: %s", idx + 1, exc)
            continue
        for img_obj in page_images:
            if len(scanned_uris) >= MAX_SCANNED_PDF_IMAGES:
                break
            try:
                jpeg_bytes, jpeg_mime, _ = process_image_bytes(bytes(img_obj.data))
                scanned_uris.append(bytes_to_data_uri(jpeg_bytes, mime_type=jpeg_mime))
            except ValueError:
                continue

    if scanned_uris:
        return PdfExtractedPayload(
            text=combined,
            page_count=total_pages,
            truncated=truncated,
            scanned_images_b64=scanned_uris,
            note=f"偵測為掃描／圖片型 PDF（共 {total_pages} 頁），已擷取 {len(scanned_uris)} 張頁圖供視覺辨識。",
        )

    return PdfExtractedPayload(
        text=combined,
        page_count=total_pages,
        truncated=truncated,
        note="此 PDF 幾乎沒有可選取文字，且未找到可直接擷取的內嵌頁圖；建議將重點頁面截圖後傳送。",
    )
