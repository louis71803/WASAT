"""SSRF-safe, size-capped, firewall-wrapped webpage reader."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urljoin

import httpx

from app.web_radar.firewall import (
    extract_clean_text_from_html,
    sanitize_untrusted_web_text,
    validate_safe_public_url,
    wrap_untrusted_web_envelope,
)

USER_AGENT = "WASAT-WebRadar/0.20 (+https://github.com/wasat-ai)"
_ALLOWED_TEXT_TYPES = (
    "text/html",
    "text/plain",
    "application/xhtml+xml",
    "application/xml",
    "text/xml",
    "application/json",
)


@dataclass(slots=True)
class WebpageFetchResult:
    """Result of SSRF-checked, size-capped, firewall-wrapped webpage fetch."""

    ok: bool
    final_url: str
    content: str = ""
    blocked_count: int = 0
    error: str = ""


async def fetch_safe_webpage(
    url: str,
    *,
    max_bytes: int = 1_048_576,
    timeout: float = 5.0,
    max_redirects: int = 3,
    resolver: Callable[[str], list[str]] | None = None,
) -> WebpageFetchResult:
    """Fetch a public webpage with per-hop SSRF validation, 1MB stream cap, and firewall wrapping."""
    current_url = (url or "").strip()
    async with httpx.AsyncClient(timeout=timeout, headers={"User-Agent": USER_AGENT}, follow_redirects=False) as client:
        for _ in range(max_redirects + 1):
            safe, reason = validate_safe_public_url(current_url, resolver=resolver)
            if not safe:
                return WebpageFetchResult(ok=False, final_url=current_url, error=reason)
            try:
                async with client.stream("GET", current_url) as resp:
                    if resp.status_code in (301, 302, 303, 307, 308):
                        loc = resp.headers.get("location")
                        if not loc:
                            return WebpageFetchResult(ok=False, final_url=current_url, error="無效的重定向回應。")
                        current_url = urljoin(current_url, loc)
                        continue
                    resp.raise_for_status()
                    ctype = (resp.headers.get("content-type") or "text/plain").split(";")[0].strip().lower()
                    if not any(ctype.startswith(prefix) for prefix in _ALLOWED_TEXT_TYPES):
                        return WebpageFetchResult(ok=False, final_url=current_url, error=f"不支援非文字內容類型：{ctype}")
                    buf = bytearray()
                    async for chunk in resp.aiter_bytes():
                        remaining = max_bytes - len(buf)
                        if remaining <= 0:
                            break
                        buf.extend(chunk[:remaining])
                    raw_text = bytes(buf).decode("utf-8", errors="replace")
                    extracted = extract_clean_text_from_html(raw_text) if "html" in ctype else raw_text[:4000]
                    clean_text, blocked = sanitize_untrusted_web_text(extracted)
                    wrapped = wrap_untrusted_web_envelope(clean_text, source_label=f"read_webpage:{current_url}")
                    return WebpageFetchResult(ok=True, final_url=current_url, content=wrapped, blocked_count=blocked)
            except httpx.HTTPError as exc:
                return WebpageFetchResult(ok=False, final_url=current_url, error=f"讀取網頁失敗：{exc}")
    return WebpageFetchResult(ok=False, final_url=current_url, error=f"網頁重定向超過上限（{max_redirects} 次）。")
