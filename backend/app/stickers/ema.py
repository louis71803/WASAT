"""Deterministic EMA adaptive frequency engine and emotional/serious-tool suppression."""

from __future__ import annotations

from collections.abc import Sequence

import aiosqlite

from app.stickers.config import (
    DEFAULT_STICKER_EMA,
    DEFAULT_TURNS_SINCE_LAST,
    StickerRuntimeConfig,
    get_sticker_config,
    upsert_sticker_setting,
)

SUPPRESSED_MOODS: frozenset[str] = frozenset({"tired_low", "stressed"})
SUPPRESSED_TOOLS: frozenset[str] = frozenset(
    {
        "plan_forget_memory",
        "execute_forget_plan",
        "propose_transaction",
        "confirm_transaction",
        "update_transaction",
    }
)


def compute_sticker_policy(mode: str, ema: float) -> tuple[int, float]:
    """Return (min_cooldown_turns, base_probability) for the configured mode and EMA."""
    norm = (mode or "adaptive").strip().lower()
    if norm == "off":
        return 999999, 0.0
    if norm == "on_demand":
        return 0, 0.0
    if norm == "low":
        return 8, 0.12
    if norm == "lively":
        return 2, 0.50
    clamped = max(0.0, min(1.0, float(ema)))
    if clamped < 0.06:
        return 8, 0.08
    if clamped < 0.22:
        return 4, 0.28
    return 1, 0.60


def should_suppress_sticker(
    *,
    user_mood_energy: str,
    used_tool_names: Sequence[str],
    explicit_request: bool,
) -> bool:
    """Return True when sending a playful sticker would be inappropriate for the turn."""
    if explicit_request:
        return False
    if (user_mood_energy or "").strip().lower() in SUPPRESSED_MOODS:
        return True
    return any(str(t).strip() in SUPPRESSED_TOOLS for t in used_tool_names)


async def _read_ema_and_turns(db: aiosqlite.Connection) -> tuple[float, int]:
    cfg = await get_sticker_config(db, include_secret=True)
    assert isinstance(cfg, StickerRuntimeConfig)
    return cfg.user_ema, cfg.turns_since_last


async def update_ema_for_user_turn(
    db: aiosqlite.Connection,
    *,
    user_sent_meme: bool,
    explicit_request: bool = False,
) -> float:
    """Update sticker_user_ema for a user message turn and increment turns_since_last."""
    old_ema, old_turns = await _read_ema_and_turns(db)
    if user_sent_meme or explicit_request:
        new_ema = min(1.0, round(0.78 * old_ema + 0.22 * 1.0, 4))
    else:
        new_ema = max(0.0, round(0.88 * old_ema, 4))
    next_turns = max(0, old_turns) + 1
    await upsert_sticker_setting(db, "sticker_user_ema", f"{new_ema:.4f}")
    await upsert_sticker_setting(db, "sticker_turns_since_last", str(next_turns))
    await db.commit()
    return new_ema


async def update_ema_for_feedback(db: aiosqlite.Connection, *, positive: bool) -> float:
    """Adjust sticker_user_ema based on explicit user reaction feedback."""
    old_ema, _ = await _read_ema_and_turns(db)
    if positive:
        new_ema = min(1.0, round(old_ema + 0.08, 4))
    else:
        new_ema = max(0.0, round(old_ema * 0.5, 4))
    await upsert_sticker_setting(db, "sticker_user_ema", f"{new_ema:.4f}")
    await db.commit()
    return new_ema


async def reset_turns_since_last(db: aiosqlite.Connection) -> None:
    """Reset turns_since_last to 0 right after the assistant sends a sticker."""
    await upsert_sticker_setting(db, "sticker_turns_since_last", "0")
    await db.commit()


__all__ = [
    "DEFAULT_STICKER_EMA",
    "DEFAULT_TURNS_SINCE_LAST",
    "SUPPRESSED_MOODS",
    "SUPPRESSED_TOOLS",
    "compute_sticker_policy",
    "reset_turns_since_last",
    "should_suppress_sticker",
    "update_ema_for_feedback",
    "update_ema_for_user_turn",
]
