"""Three-tier web search providers (Lv.0 RSS, Lv.1 Tavily/Brave, Lv.2 SearXNG)."""

from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import quote_plus

import aiosqlite
import httpx

from app.web_radar.config import WebRadarRuntimeConfig, get_web_radar_config
from app.web_radar.firewall import (
    extract_clean_text_from_html,
    normalize_url_key,
    sanitize_untrusted_web_text,
    validate_safe_public_url,
)
from app.web_radar.reader import USER_AGENT, WebpageFetchResult, fetch_safe_webpage
from app.web_radar.schemas import WebSearchProvider, WebSearchResult

logger = logging.getLogger("web_radar.providers")
_BRAVE_FRESHNESS = {"day": "pd", "week": "pw", "month": "pm"}

__all__ = [
    "WebSearchExecution", "WebpageFetchResult", "fetch_safe_webpage",
    "perform_web_search", "search_brave", "search_rss_sources", "search_searxng", "search_tavily",
]


@dataclass(slots=True)
class WebSearchExecution:
    """Aggregated sanitized search output and firewall block telemetry."""

    provider_used: WebSearchProvider
    results: list[WebSearchResult]
    note: str = ""
    blocked_count: int = 0


def _tag_local(elem: ET.Element) -> str:
    return elem.tag.rsplit("}", 1)[-1].lower()


def _parse_feed_xml(xml_text: str, source_label: str) -> list[WebSearchResult]:
    """Parse standard RSS 2.0 <item> and Atom <entry> feeds using stdlib ElementTree."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    items: list[WebSearchResult] = []
    for elem in root.iter():
        if _tag_local(elem) not in ("item", "entry"):
            continue
        title, url, snippet, pub = "", "", "", ""
        for child in elem:
            ctag, text = _tag_local(child), (child.text or "").strip()
            if ctag == "title" and text:
                title = text
            elif ctag == "link":
                url = (child.attrib.get("href") or "").strip() or text or url
            elif ctag in ("description", "summary", "content") and text and not snippet:
                snippet = extract_clean_text_from_html(text, max_chars=400)
            elif ctag in ("pubdate", "published", "updated") and text and not pub:
                pub = text
        if title and url:
            items.append(WebSearchResult(title=title, url=url, snippet=snippet, source=source_label, published_at=pub))
    return items


def _append_unique(dest: list[WebSearchResult], seen: set[str], items: list[WebSearchResult]) -> None:
    for item in items:
        key = normalize_url_key(item.url) or item.url
        if key not in seen:
            seen.add(key)
            dest.append(item)


async def search_rss_sources(
    query: str, custom_rss_urls: tuple[str, ...] | list[str] = (), *,
    limit: int = 5, timeout: float = 8.0, resolver: Callable[[str], list[str]] | None = None,
) -> list[WebSearchResult]:
    """Lv.0 zero-key search via Google News zh-TW RSS plus optional user custom RSS/Atom feeds."""
    cap = max(1, min(10, limit))
    gnews_url = f"https://news.google.com/rss/search?q={quote_plus(query)}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"
    collected: list[WebSearchResult] = []
    seen_urls: set[str] = set()
    keywords = [tok.lower() for tok in query.split() if len(tok.strip()) >= 2]
    async with httpx.AsyncClient(timeout=timeout, headers={"User-Agent": USER_AGENT}, follow_redirects=True) as client:
        try:
            resp = await client.get(gnews_url)
            resp.raise_for_status()
            _append_unique(collected, seen_urls, _parse_feed_xml(resp.text, "google_news_rss"))
        except Exception as exc:  # noqa: BLE001 — degrade gracefully across RSS sources
            logger.debug("Google News RSS fetch failed: %s", exc)
        for feed_url in custom_rss_urls:
            if not validate_safe_public_url(feed_url, resolver=resolver)[0]:
                continue
            try:
                f_resp = await client.get(feed_url)
                f_resp.raise_for_status()
                parsed = _parse_feed_xml(f_resp.text, "custom_rss")
                matched = [i for i in parsed if not keywords or any(k in f"{i.title} {i.snippet}".lower() for k in keywords)] or parsed[:2]
                _append_unique(collected, seen_urls, matched)
            except Exception as exc:  # noqa: BLE001
                logger.debug("Custom RSS fetch failed (%s): %s", feed_url, exc)
    return collected[:cap]


async def search_tavily(
    api_key: str, query: str, *, limit: int = 5, time_range: str | None = None, timeout: float = 10.0,
) -> list[WebSearchResult]:
    """Lv.1 Tavily AI Search REST API."""
    body: dict[str, object] = {
        "api_key": api_key, "query": query, "search_depth": "basic",
        "max_results": max(1, min(10, limit)), "include_answer": False,
    }
    if time_range in ("day", "week", "month"):
        body["time_range"] = time_range
    async with httpx.AsyncClient(timeout=timeout, headers={"User-Agent": USER_AGENT}) as client:
        resp = await client.post("https://api.tavily.com/search", json=body)
        resp.raise_for_status()
        data = resp.json()
    return [
        WebSearchResult(
            title=str(i.get("title") or "").strip(), url=str(i.get("url") or "").strip(),
            snippet=str(i.get("content") or "").strip(), source="tavily",
            published_at=str(i.get("published_date") or "").strip(),
        )
        for i in (data.get("results") or []) if isinstance(i, dict) and i.get("url")
    ][:limit]


async def search_brave(
    api_key: str, query: str, *, limit: int = 5, time_range: str | None = None, timeout: float = 10.0,
) -> list[WebSearchResult]:
    """Lv.1 Brave Search REST API."""
    params: dict[str, str | int] = {"q": query, "count": max(1, min(10, limit))}
    if time_range in _BRAVE_FRESHNESS:
        params["freshness"] = _BRAVE_FRESHNESS[time_range]
    headers = {"X-Subscription-Token": api_key, "Accept": "application/json", "User-Agent": USER_AGENT}
    async with httpx.AsyncClient(timeout=timeout, headers=headers) as client:
        resp = await client.get("https://api.search.brave.com/res/v1/web/search", params=params)
        resp.raise_for_status()
        data = resp.json()
    return [
        WebSearchResult(
            title=str(i.get("title") or "").strip(), url=str(i.get("url") or "").strip(),
            snippet=str(i.get("description") or "").strip(), source="brave",
            published_at=str(i.get("age") or "").strip(),
        )
        for i in ((data.get("web") or {}).get("results") or []) if isinstance(i, dict) and i.get("url")
    ][:limit]


async def search_searxng(base_url: str, query: str, *, limit: int = 5, timeout: float = 10.0) -> list[WebSearchResult]:
    """Lv.2 self-hosted SearXNG JSON search API."""
    params = {"q": query, "format": "json", "language": "zh-TW"}
    async with httpx.AsyncClient(timeout=timeout, headers={"User-Agent": USER_AGENT}) as client:
        resp = await client.get(f"{base_url.rstrip('/')}/search", params=params)
        resp.raise_for_status()
        data = resp.json()
    return [
        WebSearchResult(
            title=str(i.get("title") or "").strip(), url=str(i.get("url") or "").strip(),
            snippet=str(i.get("content") or "").strip(), source="searxng",
            published_at=str(i.get("publishedDate") or "").strip(),
        )
        for i in (data.get("results") or []) if isinstance(i, dict) and i.get("url")
    ][:limit]


async def perform_web_search(
    db: aiosqlite.Connection, query: str, *,
    limit: int = 5, time_range: str | None = None, override_cfg: WebRadarRuntimeConfig | None = None,
) -> WebSearchExecution:
    """Dispatch search across Lv.0-2 providers with graceful fallback and firewall sanitization."""
    cfg = override_cfg
    if cfg is None:
        loaded = await get_web_radar_config(db, include_secret=True)
        assert isinstance(loaded, WebRadarRuntimeConfig)
        cfg = loaded
    provider, note = cfg.provider, ""
    if provider in ("tavily", "brave") and not cfg.api_key:
        provider, note = "rss_only", f"未設定 {cfg.provider} API Key，已自動退回免費標準新聞與 RSS 模式。"
    elif provider == "searxng" and not cfg.searxng_url:
        provider, note = "rss_only", "未設定 SearXNG Base URL，已自動退回免費標準新聞與 RSS 模式。"
    if provider == "tavily":
        raw_results = await search_tavily(cfg.api_key, query, limit=limit, time_range=time_range)
    elif provider == "brave":
        raw_results = await search_brave(cfg.api_key, query, limit=limit, time_range=time_range)
    elif provider == "searxng":
        raw_results = await search_searxng(cfg.searxng_url, query, limit=limit)
    else:
        raw_results = await search_rss_sources(query, cfg.custom_rss_urls, limit=limit)
    sanitized: list[WebSearchResult] = []
    blocked_total = 0
    for item in raw_results:
        clean_title, b1 = sanitize_untrusted_web_text(item.title, max_chars=240)
        clean_snip, b2 = sanitize_untrusted_web_text(item.snippet, max_chars=500)
        blocked_total += b1 + b2
        sanitized.append(WebSearchResult(title=clean_title or "(無標題)", url=item.url, snippet=clean_snip, source=item.source, published_at=item.published_at))
    return WebSearchExecution(provider_used=provider, results=sanitized, note=note, blocked_count=blocked_total)
