"""Unified Discord native sticker & GIF picker preview intake into attachment pipeline."""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import aiosqlite

from app.agent.attachments import save_uploaded_attachment
from app.channels.discord.gif_preview import (
    ALLOWED_CDN_DOMAINS,
    DIRECT_IMG_EXTS,
    GIF_PICKER_URL_RE,
    MAX_STICKER_PREVIEW_BYTES,
    MIME_TO_EXT,
    download_safe_gif_preview,
    extract_embed_preview_urls,
    extract_gif_slug_hint,
    is_allowed_gif_cdn_url,
    resolve_gif_embeds_with_refresh,
)

logger = logging.getLogger("channels.discord.sticker_intake")

__all__ = [
    "ALLOWED_CDN_DOMAINS",
    "GIF_PICKER_URL_RE",
    "MAX_STICKER_PREVIEW_BYTES",
    "collect_discord_stickers_and_gifs",
    "download_safe_gif_preview",
    "extract_embed_preview_urls",
    "extract_gif_slug_hint",
    "is_allowed_gif_cdn_url",
    "resolve_gif_embeds_with_refresh",
]


def _format_sticker_kind(sticker: Any) -> str:
    fmt = getattr(sticker, "format", None)
    raw = str(getattr(fmt, "name", fmt) or "").strip().lower()
    return raw.rsplit(".", 1)[-1]


async def _ingest_native_stickers(
    db: aiosqlite.Connection,
    stickers: list[Any],
    *,
    conv_id: int | None,
    slots: int,
) -> tuple[list[int], list[str], int, bool]:
    att_ids: list[int] = []
    notes: list[str] = []
    had_visual = False

    for stk in stickers:
        if slots <= 0:
            break
        name = str(getattr(stk, "name", "") or "sticker").strip() or "sticker"
        fmt = _format_sticker_kind(stk)
        had_visual = True
        if fmt == "lottie":
            notes.append(f"[使用者傳送了 Discord 動態貼圖：{name}（Lottie 格式）]")
            continue

        raw_bytes: bytes | None = None
        mime = "image/gif" if fmt == "gif" else "image/png"
        ext = ".gif" if fmt == "gif" else ".png"
        read_fn = getattr(stk, "read", None)
        if callable(read_fn):
            try:
                raw_bytes = await read_fn()
            except Exception as exc:  # noqa: BLE001 — fall back to CDN URL
                logger.debug("Discord sticker.read() failed for %s: %s", name, exc)
        if not raw_bytes:
            stk_url = str(getattr(stk, "url", "") or "").strip()
            dl = await download_safe_gif_preview(stk_url) if stk_url else None
            if dl is not None:
                raw_bytes, mime, _ = dl
                ext = MIME_TO_EXT.get(mime, ext)

        if raw_bytes and len(raw_bytes) <= MAX_STICKER_PREVIEW_BYTES:
            try:
                safe_stem = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", name).strip("_")[:32] or "sticker"
                saved = await save_uploaded_attachment(
                    db, filename=f"{safe_stem}{ext}", raw_bytes=raw_bytes, content_type=mime, conversation_id=conv_id
                )
                att_ids.append(saved.id)
                slots -= 1
                notes.append(f"[來源提示：Discord 貼圖「{name}」]")
                continue
            except (ValueError, OSError) as exc:
                logger.warning("Saving Discord sticker %s failed: %s", name, exc)
        notes.append(f"[使用者傳送了 Discord 貼圖：{name}]")

    return att_ids, notes, slots, had_visual


async def collect_discord_stickers_and_gifs(
    db: aiosqlite.Connection,
    *,
    message: Any,
    raw_text: str,
    stickers: list[Any] | None = None,
    conv_id: int | None = None,
    remaining_slots: int = 4,
) -> tuple[list[int], str, bool]:
    """Ingest Discord native stickers & GIF picker previews into attachments; return (ids, text, had_visual)."""
    slots = max(0, int(remaining_slots))
    eff_stickers = list(stickers if stickers is not None else (getattr(message, "stickers", None) or []))
    att_ids, notes, slots, had_visual = await _ingest_native_stickers(db, eff_stickers, conv_id=conv_id, slots=slots)

    cleaned_text = raw_text or ""
    gif_matches = list(GIF_PICKER_URL_RE.finditer(cleaned_text))
    if gif_matches and slots > 0:
        embeds = await resolve_gif_embeds_with_refresh(message)
        preview_urls = extract_embed_preview_urls(embeds)
        for idx, match in enumerate(gif_matches):
            url = match.group(0)
            slug = extract_gif_slug_hint(url)
            candidates: list[str] = []
            if idx < len(preview_urls):
                candidates.append(preview_urls[idx])
            elif preview_urls:
                candidates.extend(preview_urls)
            if Path(urlparse(url).path).suffix.lower() in DIRECT_IMG_EXTS and url not in candidates:
                candidates.append(url)

            downloaded: tuple[bytes, str, str] | None = None
            for cand in candidates:
                downloaded = await download_safe_gif_preview(cand)
                if downloaded is not None:
                    break
            had_visual = True
            if downloaded is not None and slots > 0:
                img_bytes, img_mime, _ = downloaded
                img_ext = MIME_TO_EXT.get(img_mime, ".gif")
                slug_safe = re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff_-]+", "_", slug).strip("_")[:24] or "gif"
                try:
                    saved = await save_uploaded_attachment(
                        db,
                        filename=f"discord_gif_{slug_safe}{img_ext}",
                        raw_bytes=img_bytes,
                        content_type=img_mime,
                        conversation_id=conv_id,
                    )
                    att_ids.append(saved.id)
                    slots -= 1
                    cleaned_text = cleaned_text.replace(url, "[傳送了一張 GIF 動圖]", 1)
                    continue
                except (ValueError, OSError) as exc:
                    logger.warning("Saving Discord GIF preview failed: %s", exc)
            cleaned_text = cleaned_text.replace(url, f"[GIF 動圖：{slug}]", 1)

    if notes:
        suffix = "\n".join(notes)
        cleaned_text = f"{cleaned_text}\n{suffix}".strip() if cleaned_text.strip() else suffix
    return att_ids, cleaned_text.strip(), had_visual
