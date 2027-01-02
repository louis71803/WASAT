"""Dynamic System Prompt context block builders (Firefly, real-time status, and 5-layer memory)."""

import json
from collections.abc import Awaitable, Callable
from datetime import datetime

import aiosqlite

from app.agent.prompt_rules import (
    ANTI_SLOP_STYLE_MD,
    CORE_TOOL_SAFETY_GUARD_MD,
    DEFAULT_PERSONA_MD,
    DEFAULT_PERSONA_NAME,
    FALLBACK_TZ_OFFSETS,
    MULTI_BUBBLE_PACING_MD,
    TEMPORAL_GUARDRAILS_MD,
)
from app.finance.client import FireflyUnavailableError
from app.finance.schemas import FinanceOptionsResponse
from app.finance.service import get_finance_options
from app.notifications.service import list_recent_pending_notifications
from app.scheduler.pomodoro import pomodoro_manager

__all__ = [
    "ANTI_SLOP_STYLE_MD",
    "CORE_TOOL_SAFETY_GUARD_MD",
    "DEFAULT_PERSONA_MD",
    "DEFAULT_PERSONA_NAME",
    "FALLBACK_TZ_OFFSETS",
    "MULTI_BUBBLE_PACING_MD",
    "TEMPORAL_GUARDRAILS_MD",
    "FinanceOptionsFetcher",
    "build_firefly_context_block",
    "build_five_layer_memory_sections",
    "build_memory_brief_block",
    "build_people_entities_block",
    "build_realtime_status_block",
    "build_relationship_policies_block",
]

FinanceOptionsFetcher = Callable[[aiosqlite.Connection], Awaitable[FinanceOptionsResponse]]


async def build_firefly_context_block(
    db: aiosqlite.Connection,
    *,
    options_fetcher: FinanceOptionsFetcher = get_finance_options,
) -> str:
    """Fetch a compact summary of Firefly asset accounts, currencies, categories, and tags."""
    try:
        opts = await options_fetcher(db)
    except FireflyUnavailableError:
        return ""
    if not opts.accounts and not opts.currencies:
        return ""
    lines: list[str] = []
    acc_str = ", ".join(f'"{a.name}" [currency: {a.currency_code}]' for a in opts.accounts) or "None"
    cur_str = ", ".join(c.code for c in opts.currencies) or opts.default_currency
    lines.append(f"- Asset Accounts: {acc_str}")
    lines.append(
        "- Account Name Rule: 呼叫 `propose_transaction` 時，`source_name` / `destination_name` "
        "只填引號內的純帳戶名稱（例如 `Cash wallet`），不要附加 `[currency: ...]` 或 `(TWD)` 等幣別括號。"
    )
    lines.append(f"- Enabled Currencies: {cur_str}")
    if opts.categories:
        lines.append(f"- Available Categories: {', '.join(opts.categories)}")
    if opts.tags:
        lines.append(f"- Available Tags: {', '.join(opts.tags)}")
    lines.append(
        "- Accounting Selection Rule: 精準從上述 Categories 與 Tags 清單中挑選最符合的項目"
        "（挑選時優先遵循 L1 用戶畫像中的記帳習慣），無符合或無標籤時留空，嚴禁自行捏造。"
        'withdrawal 支出時 destination_name 預設留空 ""（商店名稱請寫於 title）。'
    )
    return "\n".join(lines)


async def _build_sticker_capability_line(db: aiosqlite.Connection) -> str | None:
    """Return a concise 1-line sticker/GIF capability hint when sticker_enabled is on."""
    try:
        rows = await (await db.execute(
            "SELECT key, value FROM app_settings WHERE key IN ('sticker_enabled', 'sticker_online_provider', 'sticker_online_api_key')"
        )).fetchall()
    except aiosqlite.OperationalError:
        return None
    mapping = {str(r["key"]): str(r["value"] or "").strip() for r in rows}
    if mapping.get("sticker_enabled", "").lower() in ("0", "false", "no", "off"):
        return None
    provider = mapping.get("sticker_online_provider", "").lower()
    if provider in ("giphy", "klipy") and bool(mapping.get("sticker_online_api_key")):
        return (
            f"- Sticker / GIF Capability: ENABLED (local library + online {provider.upper()}). "
            "When user asks for a meme/GIF/Giphy, call send_sticker with concise English search "
            "keywords (1-3 words, set prefer_online=true for GIF/Giphy requests). NEVER claim Giphy is unsupported."
        )
    return "- Sticker Capability: ENABLED (local meme/sticker library). When user asks for a meme/sticker, call send_sticker."


async def build_realtime_status_block(
    db: aiosqlite.Connection,
    *,
    now_utc: datetime | None = None,
    elapsed_gap_hint: str = "",
) -> str:
    """Build real-time Pomodoro status, conversation pace, and recent pending notifications."""
    pomo = pomodoro_manager.get_status()
    if pomo.status == "running":
        pomo_str = (
            f'Pomodoro: Running "{pomo.task_title}" '
            f"(remaining {pomo.remaining_sec // 60}m {pomo.remaining_sec % 60}s)"
        )
    elif pomo.status == "paused":
        pomo_str = (
            f'Pomodoro: Paused "{pomo.task_title}" '
            f"(remaining {pomo.remaining_sec // 60}m {pomo.remaining_sec % 60}s)"
        )
    else:
        pomo_str = "Pomodoro: None running"

    live_lines = [f"- {pomo_str}"]
    if elapsed_gap_hint.strip():
        live_lines.append(f"- Conversation Pace: {elapsed_gap_hint.strip()}")
    pending_notifs = await list_recent_pending_notifications(db, hours=6, limit=3, now_utc=now_utc)
    if pending_notifs:
        summary = ", ".join(f"[#{n.id} {n.title}]" for n in pending_notifs)
        live_lines.append(
            f"- Pending Notifications: {summary} "
            "(If user mentions completing or skipping one, call `acknowledge_notification`.)"
        )
    sticker_line = await _build_sticker_capability_line(db)
    if sticker_line:
        live_lines.append(sticker_line)
    return "## Real-time Status\n" + "\n".join(live_lines)


async def build_memory_brief_block(db: aiosqlite.Connection) -> str:
    """Load the latest Layer-3 rolling life context brief (read-only SQLite)."""
    try:
        cur = await db.execute(
            "SELECT brief_md FROM memory_briefs ORDER BY id DESC LIMIT 1"
        )
        row = await cur.fetchone()
    except aiosqlite.OperationalError:
        return ""
    if not row:
        return ""
    brief = str(row["brief_md"] or "").strip()
    if not brief:
        return ""
    return f"## Layer 3 Recent Life Brief\n{brief[:600]}"


async def build_relationship_policies_block(
    db: aiosqlite.Connection,
    *,
    limit: int = 8,
    persona_id: int | None = None,
) -> str:
    """Load active Layer-5 relationship policies for the target persona (up to 8)."""
    target_pid = persona_id
    if target_pid is None:
        try:
            p_row = await (
                await db.execute("SELECT id FROM personas WHERE is_active = 1 ORDER BY id ASC LIMIT 1")
            ).fetchone()
            target_pid = int(p_row["id"]) if p_row else 1
        except aiosqlite.OperationalError:
            target_pid = 1
    try:
        cur = await db.execute(
            """
            SELECT category, policy_key, instruction
            FROM relationship_policies
            WHERE active = 1 AND persona_id = ?
            ORDER BY CASE WHEN source = 'user_explicit' THEN 0 ELSE 1 END,
                     confidence DESC,
                     updated_at DESC
            LIMIT ?
            """,
            (target_pid, limit),
        )
        rows = await cur.fetchall()
    except aiosqlite.OperationalError:
        return ""
    if not rows:
        return ""
    lines = [
        f"- [{row['category']}] {row['instruction']}"
        for row in rows
        if str(row["instruction"] or "").strip()
    ]
    if not lines:
        return ""
    return "## Layer 5 Relationship & Companion Policies\n" + "\n".join(lines)


async def build_people_entities_block(
    db: aiosqlite.Connection,
    *,
    limit: int = 10,
) -> str:
    """Load concise Layer-4 people & relationship summaries (up to 10)."""
    try:
        cur = await db.execute(
            """
            SELECT name, aliases_json, relationship, summary
            FROM people_entities
            ORDER BY CASE WHEN source = 'user_explicit' THEN 0 ELSE 1 END,
                     updated_at DESC
            LIMIT ?
            """,
            (limit,),
        )
        rows = await cur.fetchall()
    except aiosqlite.OperationalError:
        return ""
    if not rows:
        return ""
    lines: list[str] = []
    for row in rows:
        name = str(row["name"] or "").strip()
        if not name:
            continue
        aliases_txt = ""
        try:
            aliases = json.loads(str(row["aliases_json"] or "[]"))
            if isinstance(aliases, list) and aliases:
                aliases_txt = f" ({'/'.join(str(a) for a in aliases[:3])})"
        except (json.JSONDecodeError, TypeError):
            aliases_txt = ""
        rel = str(row["relationship"] or "").strip()
        summary = str(row["summary"] or "").strip()
        meta = " — ".join(part for part in (rel, summary) if part)
        lines.append(f"- {name}{aliases_txt}: {meta}" if meta else f"- {name}{aliases_txt}")
    if not lines:
        return ""
    return "## Layer 4 Known People & Relationships\n" + "\n".join(lines)


async def build_five_layer_memory_sections(
    db: aiosqlite.Connection,
    *,
    persona_id: int | None = None,
) -> list[str]:
    """Return non-empty Layer 3/4/5 memory prompt blocks via read-only SQLite queries."""
    sections: list[str] = []
    for block in (
        await build_memory_brief_block(db),
        await build_relationship_policies_block(db, limit=8, persona_id=persona_id),
        await build_people_entities_block(db, limit=10),
    ):
        if block:
            sections.append(block)
    return sections
