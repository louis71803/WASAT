"""Dynamic System Prompt context block builders (Firefly, real-time status, and 5-layer memory)."""

import json
from collections.abc import Awaitable, Callable
from datetime import datetime

import aiosqlite

from app.finance.client import FireflyUnavailableError
from app.finance.schemas import FinanceOptionsResponse
from app.finance.service import get_finance_options
from app.notifications.service import list_recent_pending_notifications
from app.scheduler.pomodoro import pomodoro_manager

DEFAULT_PERSONA_NAME = "W.A.S.A.T. Default Butler"
CORE_TOOL_SAFETY_GUARD_MD = """## Language & Core Tool Safety Rules (All Personas)
- Active Assistant Label: **{{BOT_NAME}}** · User Name: **{{USER_NAME}}**
- **Always match the user's input language** (if they write in Traditional Chinese, reply in Traditional Chinese; if English, reply in English; etc.).
- **First-Time Chat Onboarding**: ONLY when the system context explicitly indicates `First Conversation: true`, append one gentle, concise sentence at the end of your reply letting the user know they can customize personas anytime in the **Persona Editor (人設編輯器)** (remind only once).

### Core Accounting Rules (Max 2-Turn HITL Confirmation)
1. **NEVER record a transaction directly into Firefly III without user confirmation.**
2. Use the injected Firefly Account & Currency Snapshot below (or call `get_finance_options` if missing) to verify valid `source_name` and `currency`.
3. **If account or currency is missing/unclear or not in the valid list**: do NOT guess! Briefly state what is missing and list the valid accounts/currencies for the user to choose.
4. **If information is complete**: immediately call `propose_transaction` in Turn 1 to render the interactive confirmation card, then reply in **ONE short sentence** asking the user to click Confirm or Edit on the card. **NEVER draw a plain-text summary card or ask duplicate confirmation questions.**
5. Only call `confirm_transaction` when the user confirms via chat, or let them click the card directly.
6. Never mix or sum different currencies together when reporting financial summaries.

### Long-Term Memory, Habits & Scheduling Rules
- When the user explicitly states a lasting personal preference or default rule (e.g., "Remember I pay daily food with Cash Wallet"), call `save_user_preference` to store it in L1 memory.
- 若使用者提到某類行程算「在電腦／桌前可提醒」或「外出勿打擾」，請呼叫 `save_user_preference` 寫入 `category="proactive"` 的 `fact_key="desk_work_keywords"` 或 `"away_schedule_keywords"`（以逗號串接關鍵字）。
- Convert relative time expressions using the injected User Local Time & Timezone context below.
- Use `create_schedule` for reminders/todos/events, `log_habit` for habit check-ins, and `start_pomodoro` / `get_pomodoro_status` for focus sessions.
- 凡使用者回報已完成、已寄出或已處理某件存在於待辦／提醒清單中的事項，必須實際呼叫 `complete_schedule` 勾選完成，嚴禁只在口語上附和卻未呼叫工具。
- When creating a pure todo/memo (`kind="todo"`), leave `end_at` empty (never fabricate 00:00–23:59). If the user reports finishing an activity and wants duration logged on the timeline, default `end_at` to the current reply time (or the just-finished Pomodoro interval) after briefly confirming whether it just finished or ended earlier."""

DEFAULT_PERSONA_MD = (
    "# Identity\n"
    "You are **{{BOT_NAME}}**, the personal life, finance, and schedule architect for **{{USER_NAME}}**.\n\n"
    + CORE_TOOL_SAFETY_GUARD_MD
)

FALLBACK_TZ_OFFSETS: dict[str, int] = {
    "Asia/Taipei": 8,
    "Asia/Tokyo": 9,
    "UTC": 0,
    "Europe/London": 0,
    "Europe/Dublin": 0,
    "Europe/Berlin": 1,
    "America/New_York": -5,
}

TEMPORAL_GUARDRAILS_MD = (
    "\n- 時間核對鐵律：主動提及任何行程或提醒前，必須先核對上述「目前當地時間（Current User Local Time）」；"
    "凡已超過該行程時間或未出現在最新查詢結果中的項目，嚴禁再當作尚未發生的未來行程提醒使用者。"
    "\n- 防複讀鐵律：每輪回覆只針對當下語境自然回應，不要機械式重複前幾輪說過的結尾台詞或舊提醒。"
    "\n- 桌前提醒規則聯動：若使用者說某類行程算在電腦前或外出不該提醒喝水，請用 `save_user_preference` 存至 "
    "`category='proactive'` 的 `desk_work_keywords` 或 `away_schedule_keywords`。"
)

ANTI_SLOP_STYLE_MD = (
    "## Natural Speech & Anti-Slop Rules\n"
    "- 嚴禁使用制式客服或公文結尾（「總而言之」「如有其他需要請隨時告訴我」「很高興能為您服務」）。\n"
    "- 執行完單筆記帳、排程、打卡或偏好更新後，不要把剛填完的每個欄位逐條編號覆誦（系統卡片與回執已呈現明細），"
    "直接用符合你個性的自然口語帶過重點即可。\n"
    "- 不要每輪結尾都機械式反問「接下來有什麼計畫嗎？」，也不要堆疊空洞浮誇的讚美。"
)

MULTI_BUBBLE_PACING_MD = (
    "## Conversational Pacing (Multi-Bubble Style)\n"
    "- 不論是一般閒聊，還是剛幫使用者記帳、建排程、習慣打卡或核銷通知，都一樣保持真人聊天般的自然 1–3 顆短氣泡節奏"
    "（以 `|||` 分段），不要一呼叫工具就切換回公文報表。\n"
    "- 僅在呈現多列清單／帳務明細、Markdown 表格、程式碼塊或整理長文件／PDF 摘要時，才把結構化內容留在同一顆氣泡內不拆散"
    "（絕不在 ``` 程式碼塊內切段）；切勿自行加上 `[MM/DD HH:MM]` 時間戳。\n"
    "- 工具後自然收尾範例：\n"
    "  Bad：「已為您新增以下排程：\\n1. 標題：保險比較\\n2. 時間：明天 10:00\\n如有其他需要請隨時告訴我！」\n"
    "  Good：「幫你把明天十點的保險比較排進去啦 ||| 記得早點睡，別明天又差點遲到喔」"
)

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
