"""Life context assembly and prompt building for proactive companion rules."""

from datetime import datetime
from typing import Any

import aiosqlite

from app.agent.memory import format_l1_profile_markdown
from app.agent.persona import DEFAULT_PERSONA_MD, ensure_default_persona
from app.core.persona_vars import load_persona_var_values, render_persona_placeholders
from app.finance.client import FireflyUnavailableError
from app.finance.service import get_finance_summary
from app.habits.service import list_habits
from app.proactive.schemas import ProactiveRuleResponse
from app.scheduler.service import list_schedule_items

REVIEW_RULE_TYPES = {"finance_review", "weekly_review", "monthly_review"}


def parse_bool_setting(raw: str | None, default: bool = True) -> bool:
    """Parse boolean flag from app_settings text value."""
    if raw is None:
        return default
    cleaned = raw.strip().lower()
    if cleaned in ("0", "false", "no", "off"):
        return False
    if cleaned in ("1", "true", "yes", "on"):
        return True
    return default


async def _load_persona_markdown(db: aiosqlite.Connection, persona_id: int | None) -> str:
    await ensure_default_persona(db)
    if persona_id is not None:
        row = await (await db.execute("SELECT content_md FROM personas WHERE id = ?", (persona_id,))).fetchone()
        if row:
            return str(row["content_md"])
    row = await (await db.execute("SELECT content_md FROM personas WHERE is_active = 1 LIMIT 1")).fetchone()
    return str(row["content_md"]) if row else DEFAULT_PERSONA_MD


async def assemble_companion_prompt(
    db: aiosqlite.Connection,
    rule: ProactiveRuleResponse,
    now_local: datetime,
    tz_label: str,
    *,
    persona_id: int | None = None,
    mature_open_loop: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Assemble life context (Persona, L1 profile, local time, habits, schedule, finance) for Worker LLM."""
    raw_md = await _load_persona_markdown(db, persona_id)

    s_cur = await db.execute(
        "SELECT value FROM app_settings WHERE key = 'feature_habits_enabled'"
    )
    h_row = await s_cur.fetchone()
    habits_enabled = parse_bool_setting(str(h_row["value"]) if h_row else None, True)
    user_name, bot_name = await load_persona_var_values(db)

    persona_text = render_persona_placeholders(raw_md, user_name=user_name, bot_name=bot_name)
    l1_block = await format_l1_profile_markdown(db)

    ctx_lines = [
        f"- 當前當地時間: {now_local.strftime('%Y-%m-%d %H:%M')} ({now_local.strftime('%A')}, {tz_label})",
        f"- 關懷主題: {rule.name} ({rule.rule_type})",
    ]
    if rule.prompt_hint:
        ctx_lines.append(f"- 關懷指引: {rule.prompt_hint}")

    if habits_enabled:
        habits = await list_habits(db, include_archived=False)
        if habits:
            parts = []
            for h in habits:
                if h.frequency_type == "weekly":
                    target_wk = h.target_per_week or 1
                    parts.append(
                        f"{h.icon}{h.name}(本週{h.week_count}/{target_wk}天, 連續{h.current_streak}週)"
                    )
                else:
                    parts.append(
                        f"{h.icon}{h.name}({h.today_count}/{h.target_per_day}{h.unit}, 連續{h.current_streak}天)"
                    )
            ctx_lines.append(f"- 今日與本週習慣打卡進度: {', '.join(parts)}")

    scheds = await list_schedule_items(db, status="pending", within_days=3)
    if scheds:
        s_summary = ", ".join(f"{s.title}({s.start_at or s.remind_at or '待辦'})" for s in scheds[:4])
        ctx_lines.append(f"- 近期排程與待辦: {s_summary}")

    if rule.rule_type == "weekly_review":
        try:
            goal_rows = await (
                await db.execute(
                    """
                    SELECT title FROM review_goals
                    WHERE target_year = ? AND status = 'active'
                    ORDER BY id ASC LIMIT 3
                    """,
                    (now_local.year,),
                )
            ).fetchall()
            goal_titles = [str(r["title"]).strip()[:18] for r in goal_rows if str(r["title"]).strip()]
            if goal_titles:
                ctx_lines.append(f"- {now_local.year} 進行中年度目標: {'、'.join(goal_titles)}")
            ctx_lines.append(
                "- 週回顧頁導引: 可溫和順口邀請使用者點開「時間線 → 週回顧」，"
                "花 5 分鐘一鍵拍板本週過期待辦並看看這週的學習與習慣精粹（不要重複發第二則通知）。"
            )
        except aiosqlite.OperationalError:
            pass

    if rule.rule_type in REVIEW_RULE_TYPES:
        try:
            rng = "today" if rule.rule_type == "finance_review" else "month"
            fin = await get_finance_summary(db, range_type=rng)
            ctx_lines.append(
                f"- 財務摘要 ({fin.currency}): 今日支出 {fin.today_spent}, 本月支出 {fin.month_spent}"
            )
        except FireflyUnavailableError:
            pass

    sys_content = (
        f"{persona_text}\n\n"
        f"## L1 User Profile\n{l1_block or 'None'}\n\n"
        "## Proactive Companion Rule\n"
        "請根據下方當前生活情境，以你的人設語氣主動向使用者發出一則溫暖、自然的日常問候或回顧（1～3 句話內）。"
        "嚴禁出現『系統通知』『排程觸發』等生硬字眼，並跟隨使用者慣用語言。"
    )
    user_prompt = "## 當前生活情境\n" + "\n".join(ctx_lines)
    if mature_open_loop:
        title = str(mature_open_loop.get("title") or "").strip()
        note = str(mature_open_loop.get("context_note") or "").strip()
        orig_pid = mature_open_loop.get("origin_persona_id")
        orig_name = str(mature_open_loop.get("origin_persona_name") or "").strip()
        origin_hint = (
            f"（由 {orig_name} 先前得知，可自然帶一句「聽{orig_name}提起」）"
            if orig_name and orig_pid is not None and persona_id is not None and int(orig_pid) != int(persona_id)
            else ""
        )
        detail = f"{title}：{note}" if note else title
        if detail:
            user_prompt += (
                "\n\n## Gentle Follow-up Opportunity\n"
                f"- 若語境自然，可順口輕輕關心一句「{detail}」{origin_hint}，不要生硬盤問。"
            )
    return [
        {"role": "system", "content": sys_content},
        {"role": "user", "content": user_prompt},
    ]


async def assemble_reminder_prompt(
    db: aiosqlite.Connection,
    *,
    kind: str,
    title: str,
    description: str,
    remind_at: str,
    now_local: datetime,
    tz_label: str,
    persona_id: int | None = None,
) -> list[dict[str, Any]]:
    """Assemble persona and L1 context to rewrite a triggered user reminder naturally."""
    raw_md = await _load_persona_markdown(db, persona_id)

    user_name, bot_name = await load_persona_var_values(db)
    persona_text = render_persona_placeholders(raw_md, user_name=user_name, bot_name=bot_name)
    l1_block = await format_l1_profile_markdown(db)

    sys_content = (
        f"{persona_text}\n\n"
        f"## L1 User Profile\n{l1_block or 'None'}\n\n"
        "## Scheduled Reminder Delivery\n"
        "使用者主動設定的排程/提醒時間到了！請以你的人設語氣將以下提醒轉寫為 1～2 句溫暖自然的催促訊息"
        "（例如提醒該開始了，可視情境順口問要不要幫忙啟動番茄鐘），跟隨使用者慣用語言，嚴禁出現『系統排程觸發』等機械用語。"
    )
    user_lines = [
        f"- 當前當地時間: {now_local.strftime('%Y-%m-%d %H:%M')} ({tz_label})",
        f"- 項目類型: {kind}",
        f"- 提醒標題: {title}",
    ]
    if description.strip():
        user_lines.append(f"- 補充說明: {description.strip()}")
    if remind_at.strip():
        user_lines.append(f"- 預定提醒時間: {remind_at.strip()}")

    return [
        {"role": "system", "content": sys_content},
        {"role": "user", "content": "\n".join(user_lines)},
    ]
