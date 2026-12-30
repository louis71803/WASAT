"""Sticker settings persistence in app_settings with Fernet secret encryption."""

from __future__ import annotations

from dataclasses import dataclass

import aiosqlite

from app.core.security import (
    decrypt_secret,
    encrypt_secret,
    is_masked_secret,
    mask_secret,
)
from app.stickers.schemas import (
    VALID_CONTENT_FILTERS,
    VALID_FREQUENCY_MODES,
    VALID_ONLINE_PROVIDERS,
    StickerConfigResponse,
    StickerConfigUpdate,
    StickerContentFilter,
    StickerFrequencyMode,
    StickerOnlineProvider,
)

DEFAULT_STICKER_EMA = 0.05
DEFAULT_TURNS_SINCE_LAST = 99

_SETTING_KEYS: tuple[str, ...] = (
    "sticker_enabled",
    "sticker_frequency_mode",
    "sticker_auto_collect_enabled",
    "sticker_user_ema",
    "sticker_turns_since_last",
    "sticker_online_provider",
    "sticker_online_api_key",
    "sticker_online_content_filter",
    "sticker_last_online_error",
)
_MASK_ONLY_CHARS = frozenset({"*", "•", "●"})


@dataclass(frozen=True, slots=True)
class StickerRuntimeConfig:
    """Decrypted runtime sticker configuration."""

    enabled: bool
    frequency_mode: StickerFrequencyMode
    auto_collect_enabled: bool
    user_ema: float
    turns_since_last: int
    online_provider: StickerOnlineProvider
    online_api_key: str
    online_content_filter: StickerContentFilter
    last_online_error: str | None = None


def _parse_bool(raw: str | None, default: bool) -> bool:
    if raw is None or not str(raw).strip():
        return default
    cleaned = str(raw).strip().lower()
    if cleaned in ("1", "true", "yes", "on"):
        return True
    if cleaned in ("0", "false", "no", "off"):
        return False
    return default


def _parse_float(raw: str | None, default: float) -> float:
    try:
        val = float(str(raw if raw is not None else default).strip())
        return max(0.0, min(1.0, val))
    except ValueError:
        return default


def _parse_int(raw: str | None, default: int) -> int:
    try:
        return max(0, int(str(raw if raw is not None else default).strip()))
    except ValueError:
        return default


def _parse_mode(raw: str | None) -> StickerFrequencyMode:
    cleaned = (raw or "adaptive").strip().lower()
    if cleaned in VALID_FREQUENCY_MODES:
        return cleaned  # type: ignore[return-value]
    return "adaptive"


def _parse_provider(raw: str | None) -> StickerOnlineProvider:
    cleaned = (raw or "none").strip().lower()
    if cleaned in VALID_ONLINE_PROVIDERS:
        return cleaned  # type: ignore[return-value]
    return "none"


def _parse_filter(raw: str | None) -> StickerContentFilter:
    cleaned = (raw or "medium").strip().lower()
    if cleaned in VALID_CONTENT_FILTERS:
        return cleaned  # type: ignore[return-value]
    return "medium"


def _is_masked_placeholder(raw: str) -> bool:
    cleaned = (raw or "").strip()
    if not cleaned or is_masked_secret(cleaned):
        return True
    return all(ch in _MASK_ONLY_CHARS for ch in cleaned)


def describe_effective_tier(mode: str, ema: float) -> str:
    """Return a concise Chinese label describing the active sticker frequency tier."""
    norm = (mode or "adaptive").strip().lower()
    if norm == "off":
        return "已關閉"
    if norm == "on_demand":
        return "僅開口時發圖"
    if norm == "low":
        return "低頻模式"
    if norm == "lively":
        return "活潑模式"
    if ema >= 0.22:
        return "高頻鬥圖"
    if ema >= 0.06:
        return "偶爾發圖"
    return "極低頻"


async def upsert_sticker_setting(
    db: aiosqlite.Connection,
    key: str,
    value: str,
    *,
    is_secret: bool = False,
) -> None:
    """Insert or update a single sticker setting key in app_settings."""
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


async def is_sticker_enabled(db: aiosqlite.Connection) -> bool:
    """Return True unless sticker_enabled is explicitly turned off."""
    try:
        row = await (
            await db.execute("SELECT value FROM app_settings WHERE key = 'sticker_enabled'")
        ).fetchone()
    except aiosqlite.OperationalError:
        return True
    return _parse_bool(str(row["value"]) if row else None, default=True)


async def set_sticker_last_online_error(db: aiosqlite.Connection, error_msg: str | None) -> None:
    """Persist or clear the latest online GIF diagnostic error in app_settings."""
    cleaned = (error_msg or "").strip()[:240]
    try:
        await upsert_sticker_setting(db, "sticker_last_online_error", cleaned)
        await db.commit()
    except aiosqlite.Error:
        return


async def is_sticker_auto_collect_enabled(db: aiosqlite.Connection) -> bool:
    """Return True unless sticker_auto_collect_enabled is explicitly turned off."""
    row = await (
        await db.execute("SELECT value FROM app_settings WHERE key = 'sticker_auto_collect_enabled'")
    ).fetchone()
    return _parse_bool(str(row["value"]) if row else None, default=True)


async def get_sticker_config(
    db: aiosqlite.Connection,
    *,
    include_secret: bool = False,
) -> StickerRuntimeConfig | StickerConfigResponse:
    """Read sticker config from app_settings; returns runtime dataclass if include_secret=True."""
    ph = ", ".join("?" for _ in _SETTING_KEYS)
    rows = await (
        await db.execute(f"SELECT key, value, is_secret FROM app_settings WHERE key IN ({ph})", _SETTING_KEYS)
    ).fetchall()
    mapping: dict[str, str] = {}
    for row in rows:
        raw_val = str(row["value"])
        mapping[str(row["key"])] = decrypt_secret(raw_val) if row["is_secret"] else raw_val

    runtime = StickerRuntimeConfig(
        enabled=_parse_bool(mapping.get("sticker_enabled"), default=True),
        frequency_mode=_parse_mode(mapping.get("sticker_frequency_mode")),
        auto_collect_enabled=_parse_bool(mapping.get("sticker_auto_collect_enabled"), default=True),
        user_ema=_parse_float(mapping.get("sticker_user_ema"), default=DEFAULT_STICKER_EMA),
        turns_since_last=_parse_int(mapping.get("sticker_turns_since_last"), default=DEFAULT_TURNS_SINCE_LAST),
        online_provider=_parse_provider(mapping.get("sticker_online_provider")),
        online_api_key=mapping.get("sticker_online_api_key", "").strip(),
        online_content_filter=_parse_filter(mapping.get("sticker_online_content_filter")),
        last_online_error=mapping.get("sticker_last_online_error", "").strip() or None,
    )
    if include_secret:
        return runtime
    return StickerConfigResponse(
        enabled=runtime.enabled,
        frequency_mode=runtime.frequency_mode,
        auto_collect_enabled=runtime.auto_collect_enabled,
        user_ema=round(runtime.user_ema, 4),
        turns_since_last=runtime.turns_since_last,
        effective_tier=describe_effective_tier(
            "off" if not runtime.enabled else runtime.frequency_mode,
            runtime.user_ema,
        ),
        online_provider=runtime.online_provider,
        online_api_key_masked=mask_secret(runtime.online_api_key),
        has_online_api_key=bool(runtime.online_api_key),
        online_content_filter=runtime.online_content_filter,
        last_online_error=runtime.last_online_error,
    )


async def update_sticker_config(
    db: aiosqlite.Connection,
    payload: StickerConfigUpdate,
) -> StickerConfigResponse:
    """Persist sticker settings while preserving stored Fernet key on blank/masked inputs."""
    if payload.enabled is not None:
        await upsert_sticker_setting(db, "sticker_enabled", "true" if payload.enabled else "false")
    if payload.frequency_mode is not None:
        await upsert_sticker_setting(db, "sticker_frequency_mode", _parse_mode(payload.frequency_mode))
    if payload.auto_collect_enabled is not None:
        await upsert_sticker_setting(
            db, "sticker_auto_collect_enabled", "true" if payload.auto_collect_enabled else "false"
        )
    if payload.online_provider is not None:
        await upsert_sticker_setting(db, "sticker_online_provider", _parse_provider(payload.online_provider))
        await upsert_sticker_setting(db, "sticker_last_online_error", "")
    if payload.online_api_key is not None and not _is_masked_placeholder(payload.online_api_key):
        await upsert_sticker_setting(db, "sticker_online_api_key", payload.online_api_key.strip(), is_secret=True)
        await upsert_sticker_setting(db, "sticker_last_online_error", "")
    if payload.online_content_filter is not None:
        await upsert_sticker_setting(
            db, "sticker_online_content_filter", _parse_filter(payload.online_content_filter)
        )
    await db.commit()
    res = await get_sticker_config(db, include_secret=False)
    assert isinstance(res, StickerConfigResponse)
    return res
