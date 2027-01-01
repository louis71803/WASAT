"""Zero-dependency persona placeholder renderer ({{USER_NAME}}, {{BOT_NAME}}) for all backend modules."""

from __future__ import annotations

import re

import aiosqlite

DEFAULT_USER_NAME = "Master"
DEFAULT_BOT_NAME = "W.A.S.A.T."

_USER_NAME_RE = re.compile(r"\{\{\s*USER_NAME\s*\}\}")
_BOT_NAME_RE = re.compile(r"\{\{\s*BOT_NAME\s*\}\}")


def render_persona_placeholders(text: str, *, user_name: str, bot_name: str) -> str:
    """Replace {{USER_NAME}} / {{BOT_NAME}} (including whitespace variants) with real display names."""
    if not text:
        return text
    clean_user = (user_name or "").strip() or DEFAULT_USER_NAME
    clean_bot = (bot_name or "").strip() or DEFAULT_BOT_NAME
    return _BOT_NAME_RE.sub(lambda _: clean_bot, _USER_NAME_RE.sub(lambda _: clean_user, text))


async def load_persona_var_values(
    db: aiosqlite.Connection,
    *,
    fallback_bot_name: str = "",
) -> tuple[str, str]:
    """Load (user_name, bot_name) from app_settings with safe defaults and assistant_name alias."""
    rows = await (
        await db.execute(
            "SELECT key, value FROM app_settings WHERE key IN ('user_name', 'bot_name', 'assistant_name')"
        )
    ).fetchall()
    cfg = {str(r["key"]): str(r["value"] or "").strip() for r in rows}
    user_name = cfg.get("user_name") or DEFAULT_USER_NAME
    bot_name = (
        cfg.get("bot_name")
        or cfg.get("assistant_name")
        or fallback_bot_name.strip()
        or DEFAULT_BOT_NAME
    )
    return user_name, bot_name


async def render_persona_text(
    db: aiosqlite.Connection,
    text: str,
    *,
    fallback_bot_name: str = "",
) -> str:
    """Load display names from SQLite and render placeholders in a single call."""
    user_name, bot_name = await load_persona_var_values(db, fallback_bot_name=fallback_bot_name)
    return render_persona_placeholders(text, user_name=user_name, bot_name=bot_name)
