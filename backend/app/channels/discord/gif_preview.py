"""Safe HTTPS CDN allowlist downloader and Discord GIF embed preview extractors."""

from __future__ import annotations

import ipaddress
import logging
import re
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx

logger = logging.getLogger("channels.discord.gif_preview")

MAX_STICKER_PREVIEW_BYTES = 5_242_880
MAX_GIF_REDIRECTS = 2
MAX_EMBED_PREVIEWS = 2

ALLOWED_CDN_DOMAINS: tuple[str, ...] = (
    "cdn.discordapp.com",
    "media.discordapp.net",
    "discordapp.net",
    "tenor.com",
    "giphy.com",
    "klipy.com",
)
MIME_TO_EXT: dict[str, str] = {
    "image/gif": ".gif",
    "image/webp": ".webp",
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
}
DIRECT_IMG_EXTS: frozenset[str] = frozenset({".gif", ".webp", ".png", ".jpg", ".jpeg"})

GIF_PICKER_URL_RE = re.compile(
    r"https://(?:(?:media\d*|c|static)\.)?"
    r"(?:tenor\.com|giphy\.com|klipy\.com|media\.discordapp\.net|cdn\.discordapp\.com)/[^\s<>\"']+",
    re.IGNORECASE,
)


def is_allowed_gif_cdn_url(url: str) -> bool:
    """Validate strict HTTPS, default/443 port, non-IP/non-localhost, and CDN domain allowlist."""
    raw = (url or "").strip()
    if not raw:
        return False
    parsed = urlparse(raw)
    if parsed.scheme.lower() != "https":
        return False
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host or host == "localhost" or host.endswith(".localhost"):
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    try:
        port = parsed.port
    except ValueError:
        return False
    if port is not None and port != 443:
        return False
    return any(host == dom or host.endswith(f".{dom}") for dom in ALLOWED_CDN_DOMAINS)


async def download_safe_gif_preview(
    url: str,
    *,
    max_bytes: int = MAX_STICKER_PREVIEW_BYTES,
    timeout: float = 5.0,
) -> tuple[bytes, str, str] | None:
    """Safely download an allowlisted HTTPS image/GIF preview with manual per-hop redirect checks."""
    current_url = (url or "").strip()
    if not is_allowed_gif_cdn_url(current_url):
        logger.warning("Blocked disallowed GIF/sticker preview URL: %s", current_url[:120])
        return None
    try:
        async with httpx.AsyncClient(follow_redirects=False, timeout=timeout) as client:
            for hop in range(MAX_GIF_REDIRECTS + 1):
                async with client.stream("GET", current_url) as resp:
                    if 300 <= resp.status_code < 400:
                        loc = (resp.headers.get("location") or "").strip()
                        if not loc or hop >= MAX_GIF_REDIRECTS:
                            logger.warning("GIF preview redirect rejected/exhausted: %s", current_url[:120])
                            return None
                        next_url = urljoin(current_url, loc)
                        if not is_allowed_gif_cdn_url(next_url):
                            logger.warning("Blocked disallowed GIF preview redirect target: %s", next_url[:120])
                            return None
                        current_url = next_url
                        continue
                    if resp.status_code != 200:
                        logger.warning("GIF preview HTTP %s for %s", resp.status_code, current_url[:120])
                        return None
                    ctype = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
                    if not ctype.startswith("image/"):
                        logger.warning("GIF preview non-image content-type %r for %s", ctype, current_url[:120])
                        return None
                    buf = bytearray()
                    async for chunk in resp.aiter_bytes():
                        buf.extend(chunk)
                        if len(buf) > max_bytes:
                            logger.warning("GIF preview exceeded %d bytes: %s", max_bytes, current_url[:120])
                            return None
                    if not buf:
                        return None
                    ext = MIME_TO_EXT.get(ctype) or Path(urlparse(current_url).path).suffix.lower()
                    if ext not in DIRECT_IMG_EXTS:
                        ext = ".gif"
                    fname = Path(urlparse(current_url).path).name or f"preview{ext}"
                    if not Path(fname).suffix:
                        fname = f"{fname}{ext}"
                    return bytes(buf), ("image/jpeg" if ctype == "image/jpg" else ctype), fname
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("Failed downloading GIF/sticker preview %s: %s", current_url[:120], exc)
    return None


def extract_gif_slug_hint(url: str) -> str:
    """Extract human-readable keywords from a GIF picker URL path (strip numeric IDs)."""
    path = urlparse((url or "").strip()).path
    segs = [s for s in path.split("/") if s and s.lower() not in ("view", "gifs", "media", "stickers")]
    raw_slug = Path(segs[-1]).stem if segs else ""
    words = [
        tok for tok in re.split(r"[-_\s]+", raw_slug)
        if tok and not tok.isdigit() and tok.lower() not in ("gif", "tenor", "giphy", "klipy")
    ]
    return " ".join(words[:8])[:60] or "GIF"


def extract_embed_preview_urls(embeds: list[Any] | None) -> list[str]:
    """Collect up to 2 deduplicated preview image URLs from Discord message embeds."""
    urls: list[str] = []
    seen: set[str] = set()
    for emb in embeds or []:
        etype = str(getattr(emb, "type", "") or "").lower()
        if etype and etype not in ("gifv", "image", "rich"):
            continue
        img = getattr(emb, "image", None)
        thumb = getattr(emb, "thumbnail", None)
        for obj in (img, thumb):
            for attr in ("proxy_url", "url"):
                cand = str(getattr(obj, attr, "") or "").strip()
                if cand and cand not in seen:
                    seen.add(cand)
                    urls.append(cand)
                    break
            if len(urls) >= MAX_EMBED_PREVIEWS:
                return urls
    return urls


async def resolve_gif_embeds_with_refresh(message: Any) -> list[Any]:
    """Return message embeds; refresh once via fetch_message only when a GIF picker URL lacks embeds."""
    embeds = list(getattr(message, "embeds", None) or [])
    if embeds or not GIF_PICKER_URL_RE.search(str(getattr(message, "content", "") or "")):
        return embeds
    channel = getattr(message, "channel", None)
    fetch_fn = getattr(channel, "fetch_message", None)
    msg_id = getattr(message, "id", None)
    if callable(fetch_fn) and msg_id is not None:
        try:
            refreshed = await fetch_fn(msg_id)
            return list(getattr(refreshed, "embeds", None) or [])
        except Exception as exc:  # noqa: BLE001 — fail open on Discord API errors
            logger.debug("Discord fetch_message for GIF embed refresh failed: %s", exc)
    return []
