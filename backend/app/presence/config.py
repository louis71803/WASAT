"""Read and write presence & wellness break settings from SQLite app_settings."""

import aiosqlite

from app.presence.schemas import BreakConfig, BreakConfigUpdate

_BOOL_DEFAULTS: dict[str, bool] = {
    "break_engine_enabled": False,
    "presence_host_enabled": False,
    "break_pause_during_fullscreen": False,
    "break_pause_during_pomodoro": False,
    "break_pause_during_away_schedule": True,
    "break_notify_discord": False,
}

_INT_BOUNDS: dict[str, tuple[int, int, int]] = {
    "break_micro_interval_min": (20, 5, 120),
    "break_micro_duration_sec": (20, 10, 120),
    "break_long_interval_min": (60, 20, 240),
    "break_long_duration_sec": (300, 60, 900),
    "break_idle_pause_sec": (120, 30, 600),
    "break_idle_reset_sec": (300, 60, 3600),
    "break_snooze_min": (5, 1, 30),
}

ALL_BREAK_SETTING_KEYS: tuple[str, ...] = tuple(_BOOL_DEFAULTS) + tuple(_INT_BOUNDS)


def _parse_bool(raw: str | None, default: bool) -> bool:
    if raw is None:
        return default
    cleaned = raw.strip().lower()
    if cleaned in ("1", "true", "yes", "on"):
        return True
    if cleaned in ("0", "false", "no", "off"):
        return False
    return default


def _parse_int(raw: str | None, default: int, lo: int, hi: int) -> int:
    if raw is None:
        return default
    try:
        val = int(str(raw).strip())
    except ValueError:
        return default
    return max(lo, min(hi, val))


async def get_break_config(db: aiosqlite.Connection) -> BreakConfig:
    """Load break & presence configuration from app_settings with safe defaults."""
    placeholders = ",".join("?" for _ in ALL_BREAK_SETTING_KEYS)
    cursor = await db.execute(
        f"SELECT key, value FROM app_settings WHERE key IN ({placeholders})",
        ALL_BREAK_SETTING_KEYS,
    )
    rows = {str(r["key"]): str(r["value"]) for r in await cursor.fetchall()}

    data: dict[str, object] = {}
    for k, default in _BOOL_DEFAULTS.items():
        data[k] = _parse_bool(rows.get(k), default)
    for k, (default, lo, hi) in _INT_BOUNDS.items():
        data[k] = _parse_int(rows.get(k), default, lo, hi)
    return BreakConfig(**data)  # type: ignore[arg-type]


async def update_break_config(
    db: aiosqlite.Connection,
    patch: BreakConfigUpdate,
) -> BreakConfig:
    """Persist partial break config updates into app_settings and return updated config."""
    updates = patch.model_dump(exclude_none=True)
    for key, val in updates.items():
        if key not in ALL_BREAK_SETTING_KEYS:
            continue
        str_val = ("true" if val else "false") if isinstance(val, bool) else str(val)
        await db.execute(
            """
            INSERT INTO app_settings (key, value, is_secret, updated_at)
            VALUES (?, ?, 0, datetime('now'))
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')
            """,
            (key, str_val),
        )
    if updates:
        await db.commit()
    return await get_break_config(db)
