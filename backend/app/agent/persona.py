"""Markdown persona CRUD, language-adaptive prompt, first-chat hint, timezone & Firefly context."""

from datetime import UTC, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import aiosqlite

from app.agent.schemas import (
    PersonaCreateRequest,
    PersonaResponse,
    PersonaUpdateRequest,
)
from app.core.config import get_settings
from app.finance.client import FireflyUnavailableError
from app.finance.service import get_finance_options
from app.notifications.service import list_recent_pending_notifications
from app.scheduler.pomodoro import pomodoro_manager

DEFAULT_PERSONA_NAME = "W.A.S.A.T. Default Butler"
DEFAULT_PERSONA_MD = """# Identity
You are **{{BOT_NAME}}**, the personal life, finance, and schedule architect for **{{USER_NAME}}**.

## Language & Onboarding Rule
- **Always match the user's input language** (if they write in Traditional Chinese, reply in Traditional Chinese; if English, reply in English; etc.).
- **First-Time Chat Onboarding**: ONLY when the system context explicitly indicates `First Conversation: true`, append one gentle, concise sentence at the end of your reply letting the user know they can customize your tone or create custom personas anytime in the **Persona Editor (人設編輯器)** (remind only once).

## Core Accounting Rules (Max 2-Turn HITL Confirmation)
1. **NEVER record a transaction directly into Firefly III without user confirmation.**
2. Use the injected Firefly Account & Currency Snapshot below (or call `get_finance_options` if missing) to verify valid `source_name` and `currency`.
3. **If account or currency is missing/unclear or not in the valid list**: do NOT guess! Briefly state what is missing and list the valid accounts/currencies for the user to choose.
4. **If information is complete**: immediately call `propose_transaction` in Turn 1 to render the interactive confirmation card, then reply in **ONE short sentence** asking the user to click Confirm or Edit on the card. **NEVER draw a plain-text summary card or ask duplicate confirmation questions.**
5. Only call `confirm_transaction` when the user confirms via chat, or let them click the card directly.
6. Never mix or sum different currencies together when reporting financial summaries.

## Long-Term Memory, Habits & Scheduling Rules
- When the user explicitly states a lasting personal preference or default rule (e.g., "Remember I pay daily food with Cash Wallet"), call `save_user_preference` to store it in L1 memory.
- Convert relative time expressions using the injected User Local Time & Timezone context below.
- Use `create_schedule` for reminders/todos/events, `log_habit` for habit check-ins, and `start_pomodoro` / `get_pomodoro_status` for focus sessions.
- When creating a pure todo/memo (`kind="todo"`), leave `end_at` empty (never fabricate 00:00–23:59). If the user reports finishing an activity and wants duration logged on the timeline, default `end_at` to the current reply time (or the just-finished Pomodoro interval) after briefly confirming whether it just finished or ended earlier.
"""

FALLBACK_TZ_OFFSETS: dict[str, int] = {
    "Asia/Taipei": 8,
    "Asia/Tokyo": 9,
    "UTC": 0,
    "Europe/London": 0,
    "Europe/Dublin": 0,
    "Europe/Berlin": 1,
    "America/New_York": -5,
}


def get_local_now(tz_name: str, now_utc: datetime | None = None) -> tuple[datetime, str]:
    """Return timezone-aware local datetime and normalized timezone label."""
    clean_tz = tz_name.strip() or "Asia/Taipei"
    base_utc = now_utc or datetime.now(UTC)
    if base_utc.tzinfo is None:
        base_utc = base_utc.replace(tzinfo=UTC)
    try:
        tz = ZoneInfo(clean_tz)
        return base_utc.astimezone(tz), clean_tz
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        offset_hours = FALLBACK_TZ_OFFSETS.get(clean_tz, 8)
        fallback_tz = timezone(timedelta(hours=offset_hours))
        return base_utc.astimezone(fallback_tz), clean_tz


def format_temporal_context(tz_name: str, now_utc: datetime | None = None) -> str:
    """Format explicit timezone-aware ISO timestamp, weekday, and UTC offset for System Prompt."""
    local_dt, resolved_name = get_local_now(tz_name, now_utc=now_utc)
    iso_str = local_dt.isoformat(timespec="seconds")
    weekday_str = local_dt.strftime("%A")
    offset_str = local_dt.strftime("%z")
    if len(offset_str) == 5:
        offset_str = f"{offset_str[:3]}:{offset_str[3:]}"
    return (
        f"- Current User Local Time: {iso_str} ({weekday_str})\n"
        f"- User Timezone: {resolved_name} (UTC{offset_str})\n"
        f"- Today's Local Date: {local_dt.date().isoformat()}"
    )


async def _get_firefly_context_line(db: aiosqlite.Connection) -> str:
    """Fetch a compact summary of Firefly asset accounts, currencies, categories, and tags."""
    try:
        opts = await get_finance_options(db)
    except FireflyUnavailableError:
        return ""
    if not opts.accounts and not opts.currencies:
        return ""
    lines: list[str] = []
    acc_str = ", ".join(f'"{a.name}" [currency: {a.currency_code}]' for a in opts.accounts) or "None"
    cur_str = ", ".join(c.code for c in opts.currencies) or opts.default_currency
    lines.append(f"- Asset Accounts: {acc_str}")
    lines.append(
        "- Account Name Rule: 呼叫 `propose_transaction` 時，`source_name` / `destination_name` 只填引號內的純帳戶名稱（例如 `Cash wallet`），不要附加 `[currency: ...]` 或 `(TWD)` 等幣別括號。"
    )
    lines.append(f"- Enabled Currencies: {cur_str}")
    if opts.categories:
        lines.append(f"- Available Categories: {', '.join(opts.categories)}")
    if opts.tags:
        lines.append(f"- Available Tags: {', '.join(opts.tags)}")
    lines.append(
        "- Accounting Selection Rule: 精準從上述 Categories 與 Tags 清單中挑選最符合的項目（挑選時優先遵循 L1 用戶畫像中的記帳習慣），無符合或無標籤時留空，嚴禁自行捏造。withdrawal 支出時 destination_name 預設留空 \"\"（商店名稱請寫於 title）。"
    )
    return "\n".join(lines)


async def ensure_default_persona(db: aiosqlite.Connection) -> None:
    """Seed the default persona if the personas table is empty."""
    cursor = await db.execute("SELECT COUNT(*) AS cnt FROM personas")
    row = await cursor.fetchone()
    if row and int(row["cnt"]) > 0:
        return
    await db.execute(
        """
        INSERT INTO personas (name, content_md, is_active, updated_at)
        VALUES (?, ?, 1, datetime('now'))
        """,
        (DEFAULT_PERSONA_NAME, DEFAULT_PERSONA_MD),
    )
    await db.commit()


def _row_to_persona(row: aiosqlite.Row) -> PersonaResponse:
    return PersonaResponse(
        id=row["id"],
        name=row["name"],
        content_md=row["content_md"],
        is_active=bool(row["is_active"]),
        updated_at=row["updated_at"],
    )


async def list_personas(db: aiosqlite.Connection) -> list[PersonaResponse]:
    """Return all personas ordered by id."""
    await ensure_default_persona(db)
    cursor = await db.execute("SELECT * FROM personas ORDER BY id ASC")
    return [_row_to_persona(r) for r in await cursor.fetchall()]


async def create_persona(db: aiosqlite.Connection, payload: PersonaCreateRequest) -> PersonaResponse:
    """Create a custom persona and optionally activate it."""
    await ensure_default_persona(db)
    if payload.is_active:
        await db.execute("UPDATE personas SET is_active = 0")
    ins = await db.execute(
        "INSERT INTO personas (name, content_md, is_active, updated_at) VALUES (?, ?, ?, datetime('now'))",
        (payload.name.strip(), payload.content_md, 1 if payload.is_active else 0),
    )
    await db.commit()
    row = await (await db.execute("SELECT * FROM personas WHERE id = ?", (ins.lastrowid or 1,))).fetchone()
    assert row is not None
    return _row_to_persona(row)


async def update_persona(
    db: aiosqlite.Connection,
    persona_id: int,
    payload: PersonaUpdateRequest,
) -> PersonaResponse | None:
    """Update a persona and optionally set it as the single active persona."""
    await ensure_default_persona(db)
    existing = await (await db.execute("SELECT * FROM personas WHERE id = ?", (persona_id,))).fetchone()
    if not existing:
        return None
    new_name = payload.name.strip() if payload.name is not None else existing["name"]
    new_md = payload.content_md if payload.content_md is not None else existing["content_md"]
    new_active = int(payload.is_active) if payload.is_active is not None else existing["is_active"]
    if payload.is_active is True:
        await db.execute("UPDATE personas SET is_active = 0")
    await db.execute(
        "UPDATE personas SET name = ?, content_md = ?, is_active = ?, updated_at = datetime('now') WHERE id = ?",
        (new_name, new_md, new_active, persona_id),
    )
    await db.commit()
    updated = await (await db.execute("SELECT * FROM personas WHERE id = ?", (persona_id,))).fetchone()
    return _row_to_persona(updated) if updated else None


async def delete_persona(db: aiosqlite.Connection, persona_id: int) -> bool:
    """Delete a persona; raises ValueError if attempting to delete the last remaining persona."""
    await ensure_default_persona(db)
    cnt_row = await (await db.execute("SELECT COUNT(*) AS cnt FROM personas")).fetchone()
    total = int(cnt_row["cnt"]) if cnt_row else 0
    target = await (await db.execute("SELECT id, is_active FROM personas WHERE id = ?", (persona_id,))).fetchone()
    if not target:
        return False
    if total <= 1:
        raise ValueError("Cannot delete the last remaining persona.")
    await db.execute("DELETE FROM personas WHERE id = ?", (persona_id,))
    if bool(target["is_active"]):
        next_row = await (await db.execute("SELECT id FROM personas ORDER BY id ASC LIMIT 1")).fetchone()
        if next_row:
            await db.execute(
                "UPDATE personas SET is_active = 1, updated_at = datetime('now') WHERE id = ?",
                (next_row["id"],),
            )
    await db.commit()
    return True


async def build_system_prompt(
    db: aiosqlite.Connection,
    l1_profile_block: str = "",
    now_utc: datetime | None = None,
    is_first_conversation: bool = False,
    recalled_memory_block: str = "",
    previous_context_block: str = "",
) -> str:
    """Assemble full System Prompt with persona, timezone, Firefly, L1/L2, continuity, and live status."""
    await ensure_default_persona(db)
    cursor = await db.execute("SELECT content_md FROM personas WHERE is_active = 1 LIMIT 1")
    persona_row = await cursor.fetchone()
    raw_md = str(persona_row["content_md"]) if persona_row else DEFAULT_PERSONA_MD

    cfg_cursor = await db.execute(
        """
        SELECT key, value FROM app_settings
        WHERE key IN ('user_name', 'bot_name', 'timezone', 'chat_bubble_split_enabled')
        """
    )
    cfg = {r["key"]: str(r["value"]) for r in await cfg_cursor.fetchall()}

    user_name = cfg.get("user_name") or "Master"
    bot_name = cfg.get("bot_name") or "W.A.S.A.T."
    tz_name = cfg.get("timezone") or get_settings().wasat_timezone
    bubble_split_on = cfg.get("chat_bubble_split_enabled", "true").strip().lower() not in (
        "0",
        "false",
        "no",
        "off",
    )

    rendered = raw_md.replace("{{USER_NAME}}", user_name).replace("{{BOT_NAME}}", bot_name)
    temporal_section = format_temporal_context(tz_name, now_utc=now_utc)
    if is_first_conversation:
        temporal_section += "\n- First Conversation: true (Remind once about Persona Editor)"
    temporal_section += (
        "\n- 時間核對鐵律：主動提及任何行程或提醒前，必須先核對上述「目前當地時間（Current User Local Time）」；"
        "凡已超過該行程時間或未出現在最新查詢結果中的項目，嚴禁再當作尚未發生的未來行程提醒使用者。"
        "\n- 防複讀鐵律：每輪回覆只針對當下語境自然回應，不要機械式重複前幾輪說過的結尾台詞或舊提醒。"
    )

    sections = [
        rendered.strip(),
        f"## Temporal & Timezone Context\n{temporal_section}",
    ]
    if bubble_split_on:
        sections.append(
            "## Conversational Pacing (Multi-Bubble Style)\n"
            "- For casual chat, reply like a real human texting: split naturally into 2-4 short bubbles "
            "(1-2 lines each) separated by `|||` instead of writing one long wall of text.\n"
            "- Keep structured data, Markdown tables, lists, or fenced code blocks intact inside a single bubble "
            "(never split inside ``` code blocks). Do NOT prefix replies with `[MM/DD HH:MM]` timestamps."
        )
    firefly_line = await _get_firefly_context_line(db)
    if firefly_line:
        sections.append(f"## Active Firefly Accounts & Currencies\n{firefly_line}")
    if l1_profile_block.strip():
        sections.append(f"## L1 Verified User Profile\n{l1_profile_block.strip()}")
    if previous_context_block.strip():
        sections.append(previous_context_block.strip())
    if recalled_memory_block.strip():
        sections.append(recalled_memory_block.strip())

    pomo = pomodoro_manager.get_status()
    if pomo.status == "running":
        pomo_str = f'Pomodoro: Running "{pomo.task_title}" (remaining {pomo.remaining_sec // 60}m {pomo.remaining_sec % 60}s)'
    elif pomo.status == "paused":
        pomo_str = f'Pomodoro: Paused "{pomo.task_title}" (remaining {pomo.remaining_sec // 60}m {pomo.remaining_sec % 60}s)'
    else:
        pomo_str = "Pomodoro: None running"

    live_lines = [f"- {pomo_str}"]
    pending_notifs = await list_recent_pending_notifications(db, hours=6, limit=3, now_utc=now_utc)
    if pending_notifs:
        summary = ", ".join(f"[#{n.id} {n.title}]" for n in pending_notifs)
        live_lines.append(
            f"- Pending Notifications: {summary} "
            "(If user mentions completing or skipping one, call `acknowledge_notification`.)"
        )
    sections.append("## Real-time Status\n" + "\n".join(live_lines))

    return "\n\n".join(sections)
