"""Optional online GIF search providers (GIPHY & Klipy) with user-controlled 3-tier filtering."""

from __future__ import annotations

import logging

import aiosqlite
import httpx

from app.stickers.config import StickerRuntimeConfig, get_sticker_config
from app.stickers.schemas import StickerPayload

logger = logging.getLogger("stickers.online_gif")

ONLINE_GIF_TIMEOUT_SEC = 4.0
_GIPHY_RATING_MAP: dict[str, str] = {"strict": "g", "medium": "pg-13", "off": "r"}
_KLIPY_FILTER_MAP: dict[str, str] = {"strict": "high", "medium": "medium", "off": "off"}


async def search_online_gif(
    db: aiosqlite.Connection,
    query: str,
) -> StickerPayload | None:
    """Optional online GIF search (GIPHY or Klipy) respecting user's 3-tier content_filter."""
    cfg = await get_sticker_config(db, include_secret=True)
    assert isinstance(cfg, StickerRuntimeConfig)
    if cfg.online_provider not in ("giphy", "klipy") or not cfg.online_api_key:
        return None
    clean_query = (query or "").strip()[:80] or "reaction"

    try:
        async with httpx.AsyncClient(timeout=ONLINE_GIF_TIMEOUT_SEC) as client:
            if cfg.online_provider == "giphy":
                rating = _GIPHY_RATING_MAP.get(cfg.online_content_filter, "pg-13")
                resp = await client.get(
                    "https://api.giphy.com/v1/gifs/search",
                    params={
                        "api_key": cfg.online_api_key,
                        "q": clean_query,
                        "limit": 5,
                        "rating": rating,
                        "lang": "zh-TW",
                    },
                )
                resp.raise_for_status()
                items = resp.json().get("data") or []
                for entry in items:
                    images = entry.get("images") or {}
                    chosen = images.get("fixed_height") or images.get("downsized_medium") or images.get("original") or {}
                    url = str(chosen.get("url") or "").strip()
                    if url.startswith(("http://", "https://")):
                        return StickerPayload(
                            sticker_id=None,
                            source="online_gif",
                            title=str(entry.get("title") or clean_query)[:60],
                            url=url,
                            mime_type="image/gif",
                            local_path=None,
                        )
            elif cfg.online_provider == "klipy":
                cfilter = _KLIPY_FILTER_MAP.get(cfg.online_content_filter, "medium")
                resp = await client.get(
                    f"https://api.klipy.com/v1/{cfg.online_api_key}/gifs/search",
                    params={"q": clean_query, "per_page": 5, "content_filter": cfilter},
                )
                resp.raise_for_status()
                data_obj = resp.json().get("data") or {}
                items = data_obj.get("data") if isinstance(data_obj, dict) else data_obj
                for entry in (items or []):
                    file_obj = entry.get("file") or {}
                    gif_info = (file_obj.get("md") or file_obj.get("sm") or file_obj.get("hd") or {}).get("gif") or {}
                    url = str(gif_info.get("url") or entry.get("url") or "").strip()
                    if url.startswith(("http://", "https://")):
                        return StickerPayload(
                            sticker_id=None,
                            source="online_gif",
                            title=str(entry.get("title") or clean_query)[:60],
                            url=url,
                            mime_type="image/gif",
                            local_path=None,
                        )
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        logger.debug("Online GIF search (%s) skipped fail-open: %s", cfg.online_provider, exc)
    return None
