"""Discord channel configuration persistence (app_settings + Fernet encryption) and allowlist."""

from dataclasses import dataclass

import aiosqlite

from app.channels.discord.schemas import DiscordConfigMasked, DiscordConfigUpdate
from app.core.security import (
    decrypt_secret,
    encrypt_secret,
    is_masked_secret,
    mask_secret,
)

DISCORD_SETTING_KEYS = (
    "discord_enabled",
    "discord_bot_token",
    "discord_allowed_user_id",
    "discord_notify_channel_id",
    "discord_chat_channel_id",
    "discord_debounce_ms",
    "discord_react_only_enabled",
)
DEFAULT_DISCORD_DEBOUNCE_MS = 2500
MAX_DISCORD_DEBOUNCE_MS = 6000


@dataclass(frozen=True, slots=True)
class DiscordRuntimeConfig:
    """Decrypted Discord runtime configuration."""

    enabled: bool
    bot_token: str
    allowed_user_id: str
    notify_channel_id: str
    chat_channel_id: str
    debounce_ms: int = DEFAULT_DISCORD_DEBOUNCE_MS
    react_only_enabled: bool = True


def _parse_debounce_ms(raw: str | None) -> int:
    if raw is None or not str(raw).strip():
        return DEFAULT_DISCORD_DEBOUNCE_MS
    try:
        val = int(str(raw).strip())
    except ValueError:
        return DEFAULT_DISCORD_DEBOUNCE_MS
    return max(0, min(MAX_DISCORD_DEBOUNCE_MS, val))


def _parse_bool(raw: str, default: bool = False) -> bool:
    cleaned = raw.strip().lower()
    if cleaned in ("1", "true", "yes", "on"):
        return True
    if cleaned in ("0", "false", "no", "off"):
        return False
    return default


def parse_allowed_user_ids(raw: str) -> set[int]:
    """Parse single or comma-separated numeric Discord user IDs into an integer set."""
    allowed: set[int] = set()
    for part in raw.split(","):
        cleaned = part.strip()
        if cleaned.isdigit():
            allowed.add(int(cleaned))
    return allowed


def is_user_allowed(user_id: int | str, allowed_raw: str) -> bool:
    """Return True only when user_id is explicitly present in the configured numeric allowlist."""
    try:
        uid = int(user_id)
    except (TypeError, ValueError):
        return False
    return uid in parse_allowed_user_ids(allowed_raw)


async def get_discord_runtime_config(db: aiosqlite.Connection) -> DiscordRuntimeConfig:
    """Load and decrypt Discord configuration from app_settings."""
    placeholders = ", ".join("?" for _ in DISCORD_SETTING_KEYS)
    cursor = await db.execute(
        f"SELECT key, value, is_secret FROM app_settings WHERE key IN ({placeholders})",
        DISCORD_SETTING_KEYS,
    )
    rows = await cursor.fetchall()
    mapping: dict[str, str] = {}
    for row in rows:
        raw_val = str(row["value"])
        mapping[str(row["key"])] = decrypt_secret(raw_val) if row["is_secret"] else raw_val

    return DiscordRuntimeConfig(
        enabled=_parse_bool(mapping.get("discord_enabled", "false"), default=False),
        bot_token=mapping.get("discord_bot_token", "").strip(),
        allowed_user_id=mapping.get("discord_allowed_user_id", "").strip(),
        notify_channel_id=mapping.get("discord_notify_channel_id", "").strip(),
        chat_channel_id=mapping.get("discord_chat_channel_id", "").strip(),
        debounce_ms=_parse_debounce_ms(mapping.get("discord_debounce_ms")),
        react_only_enabled=_parse_bool(mapping.get("discord_react_only_enabled", "true"), default=True),
    )


async def get_masked_discord_config(db: aiosqlite.Connection) -> DiscordConfigMasked:
    """Return Discord config with bot_token safely masked."""
    rt = await get_discord_runtime_config(db)
    return DiscordConfigMasked(
        enabled=rt.enabled,
        bot_token=mask_secret(rt.bot_token),
        has_bot_token=bool(rt.bot_token),
        allowed_user_id=rt.allowed_user_id,
        notify_channel_id=rt.notify_channel_id,
        chat_channel_id=rt.chat_channel_id,
        debounce_ms=rt.debounce_ms,
        react_only_enabled=rt.react_only_enabled,
    )


async def _upsert_setting(
    db: aiosqlite.Connection,
    key: str,
    value: str,
    *,
    is_secret: bool,
) -> None:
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


async def update_discord_config(
    db: aiosqlite.Connection,
    payload: DiscordConfigUpdate,
) -> DiscordConfigMasked:
    """Persist Discord settings into app_settings, encrypting token and preserving on blank/masked."""
    if payload.enabled is not None:
        await _upsert_setting(
            db,
            "discord_enabled",
            "true" if payload.enabled else "false",
            is_secret=False,
        )

    if payload.bot_token is not None:
        cleaned_token = payload.bot_token.strip()
        if cleaned_token and not is_masked_secret(cleaned_token):
            await _upsert_setting(db, "discord_bot_token", cleaned_token, is_secret=True)

    field_map = (
        ("discord_allowed_user_id", payload.allowed_user_id),
        ("discord_notify_channel_id", payload.notify_channel_id),
        ("discord_chat_channel_id", payload.chat_channel_id),
    )
    for key, val in field_map:
        if val is not None:
            await _upsert_setting(db, key, val.strip(), is_secret=False)

    if payload.debounce_ms is not None:
        clamped = max(0, min(MAX_DISCORD_DEBOUNCE_MS, int(payload.debounce_ms)))
        await _upsert_setting(db, "discord_debounce_ms", str(clamped), is_secret=False)

    if payload.react_only_enabled is not None:
        await _upsert_setting(
            db,
            "discord_react_only_enabled",
            "true" if payload.react_only_enabled else "false",
            is_secret=False,
        )

    await db.commit()
    return await get_masked_discord_config(db)
