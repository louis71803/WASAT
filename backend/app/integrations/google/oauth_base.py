"""Google OAuth base settings, keys, and runtime configuration model."""

from dataclasses import dataclass

import aiosqlite

from app.core.security import decrypt_secret, encrypt_secret

GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_ENDPOINT = "https://www.googleapis.com/oauth2/v2/userinfo"
GOOGLE_SCOPES = (
    "https://www.googleapis.com/auth/calendar.events "
    "https://www.googleapis.com/auth/tasks "
    "openid email"
)
STATE_TTL_SECONDS = 600

GOOGLE_SETTING_KEYS = (
    "google_enabled",
    "google_bidirectional_enabled",
    "google_pull_interval_minutes",
    "google_client_id",
    "google_client_secret",
    "google_access_token",
    "google_refresh_token",
    "google_token_expires_at",
    "google_account_email",
    "google_sync_calendar",
    "google_sync_tasks",
    "google_calendar_id",
    "google_tasklist_id",
    "google_calendar_sync_token",
    "google_tasks_last_pulled_at",
    "google_last_error",
    "google_last_synced_at",
)


@dataclass(frozen=True, slots=True)
class GoogleRuntimeConfig:
    """Decrypted Google OAuth and sync settings."""

    enabled: bool
    bidirectional_enabled: bool
    pull_interval_minutes: int
    client_id: str
    client_secret: str
    access_token: str
    refresh_token: str
    token_expires_at: str
    account_email: str
    sync_calendar: bool
    sync_tasks: bool
    calendar_id: str
    tasklist_id: str
    calendar_sync_token: str
    tasks_last_pulled_at: str
    last_error: str
    last_synced_at: str


def is_masked_or_empty(val: str | None) -> bool:
    """Return True if value is None, blank, contains '****', or consists solely of '*' / '•'."""
    if val is None:
        return True
    cleaned = val.strip()
    if not cleaned:
        return True
    if "****" in cleaned:
        return True
    return all(ch in ("*", "•") for ch in cleaned)


def parse_bool(raw: str, default: bool = False) -> bool:
    """Parse boolean value from string setting."""
    cleaned = raw.strip().lower()
    if cleaned in ("1", "true", "yes", "on"):
        return True
    if cleaned in ("0", "false", "no", "off"):
        return False
    return default


async def upsert_google_setting(
    db: aiosqlite.Connection,
    key: str,
    value: str,
    *,
    is_secret: bool = False,
) -> None:
    """Insert or update a single app_settings key with optional Fernet encryption."""
    stored = encrypt_secret(value) if is_secret and value else value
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


async def get_google_runtime_config(db: aiosqlite.Connection) -> GoogleRuntimeConfig:
    """Load and decrypt Google OAuth and sync preferences from app_settings."""
    placeholders = ", ".join("?" for _ in GOOGLE_SETTING_KEYS)
    cur = await db.execute(
        f"SELECT key, value, is_secret FROM app_settings WHERE key IN ({placeholders})",
        GOOGLE_SETTING_KEYS,
    )
    rows = await cur.fetchall()
    mapping: dict[str, str] = {}
    for row in rows:
        raw_val = str(row["value"])
        mapping[str(row["key"])] = decrypt_secret(raw_val) if row["is_secret"] else raw_val

    raw_interval = mapping.get("google_pull_interval_minutes", "10").strip()
    try:
        pull_interval = max(5, min(60, int(raw_interval)))
    except ValueError:
        pull_interval = 10

    return GoogleRuntimeConfig(
        enabled=parse_bool(mapping.get("google_enabled", "false"), default=False),
        bidirectional_enabled=parse_bool(mapping.get("google_bidirectional_enabled", "true"), default=True),
        pull_interval_minutes=pull_interval,
        client_id=mapping.get("google_client_id", "").strip(),
        client_secret=mapping.get("google_client_secret", "").strip(),
        access_token=mapping.get("google_access_token", "").strip(),
        refresh_token=mapping.get("google_refresh_token", "").strip(),
        token_expires_at=mapping.get("google_token_expires_at", "").strip(),
        account_email=mapping.get("google_account_email", "").strip(),
        sync_calendar=parse_bool(mapping.get("google_sync_calendar", "true"), default=True),
        sync_tasks=parse_bool(mapping.get("google_sync_tasks", "true"), default=True),
        calendar_id=mapping.get("google_calendar_id", "").strip() or "primary",
        tasklist_id=mapping.get("google_tasklist_id", "").strip() or "@default",
        calendar_sync_token=mapping.get("google_calendar_sync_token", "").strip(),
        tasks_last_pulled_at=mapping.get("google_tasks_last_pulled_at", "").strip(),
        last_error=mapping.get("google_last_error", "").strip(),
        last_synced_at=mapping.get("google_last_synced_at", "").strip(),
    )
