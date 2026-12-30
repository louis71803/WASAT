"""Web Radar configuration persistence in app_settings with Fernet secret encryption."""

from __future__ import annotations

from dataclasses import dataclass

import aiosqlite

from app.core.security import (
    decrypt_secret,
    encrypt_secret,
    is_masked_secret,
    mask_secret,
)
from app.web_radar.schemas import (
    WebRadarConfigResponse,
    WebRadarConfigUpdate,
    WebSearchProvider,
)

MAX_CUSTOM_RSS_URLS = 15
VALID_PROVIDERS: frozenset[str] = frozenset({"rss_only", "tavily", "brave", "searxng"})
_SETTING_KEYS: tuple[str, ...] = (
    "web_radar_enabled",
    "web_search_provider",
    "web_search_api_key",
    "web_search_searxng_url",
    "web_radar_custom_rss_urls",
    "web_firewall_blocked_count",
    "web_radar_proactive_share_enabled",
    "web_radar_weekly_share_cap",
)
_MASK_ONLY_CHARS = frozenset({"*", "•", "●"})


@dataclass(frozen=True, slots=True)
class WebRadarRuntimeConfig:
    """Decrypted runtime configuration for Web Radar."""

    enabled: bool
    provider: WebSearchProvider
    api_key: str
    searxng_url: str
    custom_rss_urls: tuple[str, ...]
    firewall_blocked_count: int
    proactive_share_enabled: bool = False
    weekly_share_cap: int = 3


def _parse_bool(raw: str | None, default: bool = False) -> bool:
    if raw is None or not str(raw).strip():
        return default
    cleaned = str(raw).strip().lower()
    if cleaned in ("1", "true", "yes", "on"):
        return True
    if cleaned in ("0", "false", "no", "off"):
        return False
    return default


def _parse_provider(raw: str | None) -> WebSearchProvider:
    cleaned = (raw or "rss_only").strip().lower()
    if cleaned in VALID_PROVIDERS:
        return cleaned  # type: ignore[return-value]
    return "rss_only"


def _parse_int(raw: str | None, default: int = 0) -> int:
    if raw is None or not str(raw).strip():
        return default
    try:
        return max(0, int(str(raw).strip()))
    except ValueError:
        return default


def parse_custom_rss_urls(raw: str | list[str] | tuple[str, ...] | None) -> list[str]:
    """Normalize newline-separated or list RSS URLs (http/https only, deduplicated, <= 15)."""
    items = raw.splitlines() if isinstance(raw, str) else list(raw or [])
    result: list[str] = []
    seen: set[str] = set()
    for item in items:
        cleaned = str(item or "").strip()
        if not cleaned or not cleaned.lower().startswith(("http://", "https://")):
            continue
        if cleaned not in seen:
            seen.add(cleaned)
            result.append(cleaned)
        if len(result) >= MAX_CUSTOM_RSS_URLS:
            break
    return result


def is_masked_placeholder(raw: str) -> bool:
    """Return True if value is blank, contains '****', or is made solely of mask characters."""
    cleaned = (raw or "").strip()
    if not cleaned or is_masked_secret(cleaned):
        return True
    return all(ch in _MASK_ONLY_CHARS for ch in cleaned)


async def _upsert_setting(db: aiosqlite.Connection, key: str, value: str, *, is_secret: bool) -> None:
    stored = encrypt_secret(value) if is_secret else value
    await db.execute(
        """
        INSERT INTO app_settings (key, value, is_secret, updated_at)
        VALUES (?, ?, ?, datetime('now'))
        ON CONFLICT(key) DO UPDATE SET
            value = excluded.value,
            is_secret = excluded.is_secret,
            updated_at = datetime('now')
        """,
        (key, stored, 1 if is_secret else 0),
    )


async def is_web_radar_enabled(db: aiosqlite.Connection) -> bool:
    """Fast single-key check returning True only when web_radar_enabled is explicitly enabled."""
    row = await (await db.execute("SELECT value FROM app_settings WHERE key = 'web_radar_enabled'")).fetchone()
    return _parse_bool(str(row["value"]) if row else None, default=False)


async def get_web_radar_config(
    db: aiosqlite.Connection,
    *,
    include_secret: bool = False,
) -> WebRadarRuntimeConfig | WebRadarConfigResponse:
    """Read Web Radar config; returns decrypted runtime dataclass when include_secret=True."""
    ph = ", ".join("?" for _ in _SETTING_KEYS)
    rows = await (
        await db.execute(f"SELECT key, value, is_secret FROM app_settings WHERE key IN ({ph})", _SETTING_KEYS)
    ).fetchall()
    mapping: dict[str, str] = {}
    for row in rows:
        raw_val = str(row["value"])
        mapping[str(row["key"])] = decrypt_secret(raw_val) if row["is_secret"] else raw_val

    api_key = mapping.get("web_search_api_key", "").strip()
    rss_urls = parse_custom_rss_urls(mapping.get("web_radar_custom_rss_urls", ""))
    weekly_cap = max(0, min(50, _parse_int(mapping.get("web_radar_weekly_share_cap"), default=3)))
    runtime = WebRadarRuntimeConfig(
        enabled=_parse_bool(mapping.get("web_radar_enabled"), default=False),
        provider=_parse_provider(mapping.get("web_search_provider")),
        api_key=api_key,
        searxng_url=mapping.get("web_search_searxng_url", "").strip(),
        custom_rss_urls=tuple(rss_urls),
        firewall_blocked_count=_parse_int(mapping.get("web_firewall_blocked_count"), default=0),
        proactive_share_enabled=_parse_bool(mapping.get("web_radar_proactive_share_enabled"), default=False),
        weekly_share_cap=weekly_cap,
    )
    if include_secret:
        return runtime
    return WebRadarConfigResponse(
        enabled=runtime.enabled,
        provider=runtime.provider,
        api_key_masked=mask_secret(runtime.api_key),
        has_api_key=bool(runtime.api_key),
        searxng_url=runtime.searxng_url,
        custom_rss_urls=list(runtime.custom_rss_urls),
        firewall_blocked_count=runtime.firewall_blocked_count,
        proactive_share_enabled=runtime.proactive_share_enabled,
        weekly_share_cap=runtime.weekly_share_cap,
    )


async def update_web_radar_config(
    db: aiosqlite.Connection,
    payload: WebRadarConfigUpdate,
) -> WebRadarConfigResponse:
    """Persist Web Radar settings while preserving stored Fernet API key on blank/masked values."""
    if payload.enabled is not None:
        await _upsert_setting(db, "web_radar_enabled", "true" if payload.enabled else "false", is_secret=False)
    if payload.provider is not None:
        await _upsert_setting(db, "web_search_provider", _parse_provider(payload.provider), is_secret=False)
    if payload.api_key is not None and not is_masked_placeholder(payload.api_key):
        await _upsert_setting(db, "web_search_api_key", payload.api_key.strip(), is_secret=True)
    if payload.searxng_url is not None:
        await _upsert_setting(db, "web_search_searxng_url", payload.searxng_url.strip(), is_secret=False)
    if payload.custom_rss_urls is not None:
        cleaned_rss = parse_custom_rss_urls(payload.custom_rss_urls)
        await _upsert_setting(db, "web_radar_custom_rss_urls", "\n".join(cleaned_rss), is_secret=False)
    if payload.proactive_share_enabled is not None:
        await _upsert_setting(
            db,
            "web_radar_proactive_share_enabled",
            "true" if payload.proactive_share_enabled else "false",
            is_secret=False,
        )
    if payload.weekly_share_cap is not None:
        clamped_cap = max(0, min(50, int(payload.weekly_share_cap)))
        await _upsert_setting(db, "web_radar_weekly_share_cap", str(clamped_cap), is_secret=False)
    await db.commit()
    res = await get_web_radar_config(db, include_secret=False)
    assert isinstance(res, WebRadarConfigResponse)
    return res


async def increment_firewall_blocked_count(db: aiosqlite.Connection, delta: int = 1) -> int:
    """Atomically increment cumulative reverse-firewall block counter in app_settings."""
    if delta <= 0:
        return 0
    row = await (await db.execute("SELECT value FROM app_settings WHERE key = 'web_firewall_blocked_count'")).fetchone()
    next_val = _parse_int(str(row["value"]) if row else "0", default=0) + int(delta)
    await _upsert_setting(db, "web_firewall_blocked_count", str(next_val), is_secret=False)
    await db.commit()
    return next_val
