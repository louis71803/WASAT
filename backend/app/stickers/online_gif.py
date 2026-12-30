"""Optional online GIF search providers (GIPHY & Klipy) with mood translation and diagnostics."""

from __future__ import annotations

import logging
import random
import time

import aiosqlite
import httpx

from app.core.security import is_masked_secret
from app.stickers.config import (
    StickerRuntimeConfig,
    get_sticker_config,
    set_sticker_last_online_error,
)
from app.stickers.schemas import StickerOnlineTestResponse, StickerPayload

logger = logging.getLogger("stickers.online_gif")

ONLINE_GIF_TIMEOUT_SEC = 5.0
ONLINE_GIF_CANDIDATE_LIMIT = 8
_GIPHY_RATING_MAP: dict[str, str] = {"strict": "g", "medium": "pg-13", "off": "r"}
_KLIPY_FILTER_MAP: dict[str, str] = {"strict": "high", "medium": "medium", "off": "off"}

MOOD_TO_GIF_QUERY: dict[str, str] = {
    "laugh": "anime laugh funny",
    "happy": "anime happy smile",
    "smug": "anime smug",
    "tsundere": "anime blush",
    "surprised": "shocked meme",
    "angry": "anime angry",
    "sad": "sad cat meme",
    "shy": "anime shy blush",
    "caring": "warm hug cute",
    "yummy": "delicious food anime",
    "unimpressed": "cat staring unimpressed",
    "panic": "panicking meme",
    "dizzy": "confused dizzy meme",
    "playful": "mischievous cat meme",
}


def resolve_gif_query_for_mood(mood: str | None, fallback: str = "reaction meme") -> str:
    """Translate an avatar expression / mood label into a concise English GIF search query."""
    key = (mood or "").strip().lower()
    return MOOD_TO_GIF_QUERY.get(key) or fallback


def _format_http_error(exc: httpx.HTTPStatusError) -> str:
    code = exc.response.status_code
    if code in (401, 403):
        return f"HTTP {code} API Key 無效或未授權"
    if code == 429:
        return "HTTP 429 請求過於頻繁（已達限流）"
    return f"HTTP {code}"


def _extract_giphy_candidates(items: list[dict], fallback_title: str) -> list[StickerPayload]:
    candidates: list[StickerPayload] = []
    for entry in items:
        if not isinstance(entry, dict):
            continue
        images = entry.get("images") or {}
        chosen = (
            images.get("downsized_medium")
            or images.get("fixed_height")
            or images.get("original")
            or {}
        )
        url = str(chosen.get("url") or "").strip()
        if url.startswith(("http://", "https://")):
            candidates.append(
                StickerPayload(
                    sticker_id=None,
                    source="online_gif",
                    title=str(entry.get("title") or fallback_title)[:60],
                    url=url,
                    mime_type="image/gif",
                    local_path=None,
                )
            )
    return candidates


def _extract_klipy_candidates(items: list[dict], fallback_title: str) -> list[StickerPayload]:
    candidates: list[StickerPayload] = []
    for entry in items:
        if not isinstance(entry, dict):
            continue
        file_obj = entry.get("file") or {}
        gif_info = (file_obj.get("md") or file_obj.get("sm") or file_obj.get("hd") or {}).get("gif") or {}
        url = str(gif_info.get("url") or entry.get("url") or "").strip()
        if url.startswith(("http://", "https://")):
            candidates.append(
                StickerPayload(
                    sticker_id=None,
                    source="online_gif",
                    title=str(entry.get("title") or fallback_title)[:60],
                    url=url,
                    mime_type="image/gif",
                    local_path=None,
                )
            )
    return candidates


async def _fetch_online_gif_once(
    *,
    provider: str,
    api_key: str,
    content_filter: str,
    query: str,
) -> tuple[StickerPayload | None, str | None]:
    """Fetch up to 8 online GIF candidates from GIPHY/Klipy and pick 1 randomly."""
    clean_query = (query or "").strip()[:80] or "reaction meme"
    try:
        async with httpx.AsyncClient(timeout=ONLINE_GIF_TIMEOUT_SEC) as client:
            if provider == "giphy":
                rating = _GIPHY_RATING_MAP.get(content_filter, "pg-13")
                resp = await client.get(
                    "https://api.giphy.com/v1/gifs/search",
                    params={
                        "api_key": api_key,
                        "q": clean_query,
                        "limit": ONLINE_GIF_CANDIDATE_LIMIT,
                        "rating": rating,
                    },
                )
                resp.raise_for_status()
                items = resp.json().get("data") or []
                candidates = _extract_giphy_candidates(items if isinstance(items, list) else [], clean_query)
            elif provider == "klipy":
                cfilter = _KLIPY_FILTER_MAP.get(content_filter, "medium")
                resp = await client.get(
                    f"https://api.klipy.com/v1/{api_key}/gifs/search",
                    params={
                        "q": clean_query,
                        "per_page": ONLINE_GIF_CANDIDATE_LIMIT,
                        "content_filter": cfilter,
                    },
                )
                resp.raise_for_status()
                data_obj = resp.json().get("data") or {}
                raw_items = data_obj.get("data") if isinstance(data_obj, dict) else data_obj
                candidates = _extract_klipy_candidates(raw_items if isinstance(raw_items, list) else [], clean_query)
            else:
                return None, f"不支援的線上 GIF 來源：{provider}"
    except httpx.HTTPStatusError as exc:
        return None, _format_http_error(exc)
    except httpx.TimeoutException:
        return None, f"連線逾時（>{int(ONLINE_GIF_TIMEOUT_SEC)}s）"
    except httpx.HTTPError as exc:
        return None, f"網路連線錯誤：{exc}"
    except (ValueError, KeyError, TypeError) as exc:
        return None, f"回應格式解析失敗：{exc}"

    if not candidates:
        return None, f"搜尋「{clean_query}」回傳 0 筆結果"
    return random.choice(candidates), None


async def search_online_gif_detailed(
    db: aiosqlite.Connection,
    query: str,
) -> tuple[StickerPayload | None, str | None]:
    """Search configured online GIF provider, recording diagnostic warnings on error."""
    cfg = await get_sticker_config(db, include_secret=True)
    assert isinstance(cfg, StickerRuntimeConfig)
    if cfg.online_provider not in ("giphy", "klipy") or not cfg.online_api_key:
        return None, "online_gif_not_configured"

    chosen, err = await _fetch_online_gif_once(
        provider=cfg.online_provider,
        api_key=cfg.online_api_key,
        content_filter=cfg.online_content_filter,
        query=query,
    )
    if chosen is not None:
        await set_sticker_last_online_error(db, None)
        return chosen, None
    err_msg = err or "未知錯誤"
    logger.warning("Online GIF search (%s) failed for %r: %s", cfg.online_provider, query, err_msg)
    await set_sticker_last_online_error(db, f"{cfg.online_provider.upper()}: {err_msg}")
    return None, err_msg


async def search_online_gif(
    db: aiosqlite.Connection,
    query: str,
) -> StickerPayload | None:
    """Backward-compatible helper returning only StickerPayload or None."""
    chosen, _ = await search_online_gif_detailed(db, query)
    return chosen


async def test_online_gif_connection(
    db: aiosqlite.Connection,
    *,
    provider: str | None = None,
    api_key: str | None = None,
    content_filter: str | None = None,
    query: str = "cat laugh",
) -> StickerOnlineTestResponse:
    """Test GIPHY or Klipy connectivity (supports unsaved form values or saved config)."""
    cfg = await get_sticker_config(db, include_secret=True)
    assert isinstance(cfg, StickerRuntimeConfig)

    eff_provider = (provider or cfg.online_provider or "none").strip().lower()
    raw_key = (api_key or "").strip()
    eff_key = raw_key if (raw_key and not is_masked_secret(raw_key)) else cfg.online_api_key
    eff_filter = (content_filter or cfg.online_content_filter or "medium").strip().lower()
    eff_query = (query or "").strip() or "cat laugh"

    if eff_provider not in ("giphy", "klipy"):
        return StickerOnlineTestResponse(
            ok=False,
            provider=eff_provider,
            message="請先選擇 GIPHY 或 Klipy 作為線上來源。",
        )
    if not eff_key:
        return StickerOnlineTestResponse(
            ok=False,
            provider=eff_provider,
            message=f"請先填入 {eff_provider.upper()} API Key 再進行測試。",
        )

    t0 = time.perf_counter()
    chosen, err = await _fetch_online_gif_once(
        provider=eff_provider,
        api_key=eff_key,
        content_filter=eff_filter,
        query=eff_query,
    )
    latency_ms = max(1, int((time.perf_counter() - t0) * 1000))
    if chosen is not None:
        if eff_provider == cfg.online_provider:
            await set_sticker_last_online_error(db, None)
        return StickerOnlineTestResponse(
            ok=True,
            provider=eff_provider,
            latency_ms=latency_ms,
            sample_url=chosen.url,
            sample_title=chosen.title,
            message=f"{eff_provider.upper()} 連線成功（{latency_ms}ms）",
        )

    err_msg = err or "連線失敗"
    logger.warning("Online GIF test (%s) failed: %s", eff_provider, err_msg)
    if eff_provider == cfg.online_provider:
        await set_sticker_last_online_error(db, f"{eff_provider.upper()}: {err_msg}")
    return StickerOnlineTestResponse(
        ok=False,
        provider=eff_provider,
        latency_ms=latency_ms,
        sample_url=None,
        sample_title="",
        message=err_msg,
    )
