"""Prompt builders, strict JSON parsing, and offline fallbacks for Annual Reviews & Goal Coach."""

from __future__ import annotations

import json
import re
from typing import Any

from app.llm.text_utils import strip_think_tags

_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)


def build_annual_ai_prompts(
    year: int,
    start_date: str,
    end_date: str,
    persona_md: str,
    stats: dict[str, Any],
    memory_ctx: dict[str, Any],
) -> tuple[str, str]:
    """Build system & user prompts instructing Worker LLM to produce JSON + Markdown letter."""
    reflections = memory_ctx.get("user_reflections") or []
    reflection_rule = (
        "4. 使用者在下方提供了親筆自省筆記（Groups 1–5）：請將他的體悟、能量線索、關鍵關係與價值觀"
        "**自然隱約融入** `quarterly_highlights`、`dimensions` 與 `recurring_patterns` 中作為珍貴的質化主觀統計，"
        "**嚴禁像機器人逐字照抄或列出題號（如 A01/A03）**。\n"
        if reflections
        else ""
    )
    sys_prompt = (
        f"{persona_md}\n\n"
        "## Annual Review Synthesis Task\n"
        "你正在協助使用者完成年度回顧報告。下方所有金額、淨資產、匯率折算、專注時數與達成率"
        "均已由 Python 精確計算完成，**嚴禁自行重新加減乘除或捏造不存在的數字與事件**。\n"
        "請輸出**唯一一個合法 JSON 物件**（不要包在額外解說裡），欄位結構如下：\n"
        "{\n"
        '  "quarterly_highlights": {"Q1": "...", "Q2": "...", "Q3": "...", "Q4": "..."},\n'
        '  "dimensions": {\n'
        '    "work_study": "工作與學業盤點（具體、溫和）",\n'
        '    "health_energy": "健康與能量盤點",\n'
        '    "relationships": "關係與連結盤點",\n'
        '    "self_investment": "自我投資與資源分配盤點"\n'
        "  },\n"
        '  "goals_review": "對當年度目標的對照評論（若當年未設目標則溫和說明）",\n'
        '  "recurring_patterns": ["反覆出現的生活線索 1", "線索 2"],\n'
        '  "suggested_next_goals": ["建議明年輕量方向 1", "方向 2"],\n'
        '  "companion_letter": "以你的人設口吻寫給使用者的溫暖年度短評信（完整 Markdown，僅使用 ## / ### 標題，禁止使用 ####）"\n'
        "}\n"
        "寫作規則：\n"
        "1. 若某季度尚未到來或完全無資料，該季請誠實填寫空字串 \"\"，絕不編造；跟隨使用者語言。\n"
        f"2. `companion_letter` 目標檢視：若當年（{year}）曾設定過 `year_goals`，務必在信中溫暖自然地回顧哪些目標達成了、"
        "哪些做了調整或還在路上（不責怪意志力，肯定努力與方向調整）；若當年未設過目標、但已寫下明年"
        f"（{year + 1}）`next_year_goals`，請在信尾順口為新目標應援打氣。\n"
        "3. `companion_letter` 全文僅允許使用 `##` 與 `###` 標題層級，**嚴禁使用 `####`**。\n"
        f"{reflection_rule}"
    )
    mem_for_json = {k: v for k, v in memory_ctx.items() if k != "user_reflections"}
    compact_payload = {
        "period": {"year": year, "start_date": start_date, "end_date": end_date},
        "finance_consolidated": (stats.get("finance") or {}).get("consolidated"),
        "finance_top_categories": (stats.get("finance") or {}).get("top_categories_base"),
        "finance_investments": (stats.get("finance") or {}).get("investments"),
        "focus": stats.get("focus"),
        "habits": stats.get("habits"),
        "diary": stats.get("diary"),
        "schedules": stats.get("schedules"),
        "memory_context": mem_for_json,
    }
    user_parts = [
        (
            f"以下是 {year} 年（{start_date} ～ {end_date}）的精算統計與記憶材料：\n"
            f"```json\n{json.dumps(compact_payload, ensure_ascii=False, indent=2)[:12000]}\n```"
        )
    ]
    if reflections:
        refl_lines = [f"- {item['title']}\n  {item['answer']}" for item in reflections]
        user_parts.append("## User Self-Reflections (Groups 1–5)\n" + "\n".join(refl_lines)[:3500])
    return sys_prompt, "\n\n".join(user_parts)


def parse_annual_ai_json(raw_text: str) -> dict[str, Any] | None:
    """Extract and validate structured JSON from Worker LLM output."""
    cleaned = strip_think_tags(raw_text).strip()
    m = _FENCE_RE.search(cleaned)
    candidate = m.group(1).strip() if m else cleaned
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        parsed = json.loads(candidate[start : end + 1])
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def build_offline_annual_ai_summary(
    year: int,
    stats: dict[str, Any],
    memory_ctx: dict[str, Any],
) -> tuple[dict[str, Any], str]:
    """Deterministic structured fallback when Worker LLM is offline or unconfigured."""
    focus = stats.get("focus", {})
    habits = stats.get("habits", {})
    diary = stats.get("diary", {})
    fin = stats.get("finance", {})
    cons = fin.get("consolidated") or {}
    goals = memory_ctx.get("year_goals") or []
    q_samples = diary.get("quarterly_samples") or {}

    quarters = {
        q: (
            "、".join((item.get("title") or item.get("snippet", "")[:24]) for item in q_samples.get(q, [])[:2])
            if q_samples.get(q)
            else ""
        )
        for q in ("Q1", "Q2", "Q3", "Q4")
    }
    dims = {
        "work_study": f"區間內累計專注 {focus.get('total_hours', 0)} 小時（共 {focus.get('total_sessions', 0)} 次番茄鐘）。",
        "health_energy": f"習慣活躍 {habits.get('active_days', 0)} 天，最長連續 {habits.get('longest_streak', 0)} 天，留下 {diary.get('total_entries', 0)} 篇日記。",
        "relationships": (
            f"記憶中記錄了 {len(memory_ctx.get('people', []))} 位重要連結人物。"
            if memory_ctx.get("people")
            else "尚無紀錄互動人物，可在下方工作坊寫下想感謝的對象。"
        ),
        "self_investment": (
            f"折合 {cons.get('base_currency', 'TWD')} 總支出 {cons.get('total_spent_base', 0):,.2f}、期末總淨資產 {cons.get('total_net_worth_base', 0):,.2f}。"
            if fin.get("firefly_available") and cons
            else "Firefly III 未連線，待連線後可檢視完整收支與淨資產軌跡。"
        ),
    }
    goals_review = (
        f"今年共追蹤 {len(goals)} 個目標，已完成 {sum(1 for g in goals if g.get('status') == 'completed')} 項。"
        if goals
        else "今年尚未設定年度目標，建議挑選 1–2 個小而明確的明年方向。"
    )
    summary = {
        "quarterly_highlights": quarters,
        "dimensions": dims,
        "goals_review": goals_review,
        "recurring_patterns": ["保留讓你穩定的小習慣，逐步減少耗能雜務。"],
        "suggested_next_goals": ["每月花 10 分鐘做一次月度修正系統回顧", "設定一個年中回看日確認方向"],
    }
    letter = "\n".join(
        [
            f"## ✨ {year} 年度回顧總覽",
            "",
            f"- 專注投入：**{focus.get('total_hours', 0)} 小時**（{focus.get('total_sessions', 0)} 次番茄鐘）",
            f"- 習慣累積：**{habits.get('active_days', 0)} 活躍天**（最長連勝 {habits.get('longest_streak', 0)} 天）",
            f"- 心情與記錄：**{diary.get('total_entries', 0)} 篇日記**",
            "",
            "### 四維觀察",
            f"- **工作與學業**：{dims['work_study']}",
            f"- **健康與能量**：{dims['health_energy']}",
            f"- **關係與連結**：{dims['relationships']}",
            f"- **自我投資**：{dims['self_investment']}",
        ]
    )
    return summary, letter


def build_synthesis_prompts(
    year: int,
    persona_md: str,
    answered_pairs: list[tuple[str, str, str]],
) -> tuple[str, str]:
    """Build prompts asking Worker LLM for structured synthesis Markdown + adoptable action cards."""
    sys_prompt = (
        f"{persona_md}\n\n"
        "## Annual Reflection Synthesis\n"
        "使用者剛剛在年度慢想工作坊裡手寫了幾題反思。請閱讀他的真實文字並輸出**唯一一個合法 JSON 物件**：\n"
        "{\n"
        '  "synthesis_md": "使用 ## 與 ### 標題（嚴禁 ####）的溫暖深度提煉文：抓出 2–3 條反覆出現的核心線索與價值觀，尊重原意、不說教不編造。",\n'
        '  "action_suggestions": [\n'
        "    {\n"
        '      "title": "精簡可落地行動標題（<= 30 字）",\n'
        '      "goal_type": "monthly_experiment | keep_practice | annual_goal",\n'
        '      "category": "work_study | health | relationships | finance | self_growth | life",\n'
        '      "why_note": "1 句具體做法或無壓力執行方式（<= 80 字）"\n'
        "    }\n"
        "  ]\n"
        "}\n"
        "請提供 2–4 個輕量、可控且不空泛的 `action_suggestions`。"
    )
    lines = [f"### {qid} {title}\n{ans}" for qid, title, ans in answered_pairs]
    user_prompt = f"以下是使用者在 {year} 年回顧中手寫的回答：\n\n" + "\n\n".join(lines)
    return sys_prompt, user_prompt


def build_goal_coach_prompts(
    persona_md: str,
    *,
    target_year: int,
    title: str,
    category: str,
    goal_type: str,
    why_note: str,
    review_context: str,
) -> tuple[str, str]:
    """Build prompts for Goal Coach to refine vague/outcome goals into 2-3 controllable lead steps."""
    sys_prompt = (
        f"{persona_md}\n\n"
        "## Goal Coach Task\n"
        "使用者正在設定年度目標或小實驗（可能偏結果型或較抽象，如「交到女朋友」「找好工作」）。\n"
        "請以你的人設口吻溫柔肯定他的願望，幫他微調文字（不硬改原意），並拆解出 **2–3 個使用者 100% 能自己掌控的輸入型小行動（Lead Measures）**。\n"
        "請輸出**唯一一個合法 JSON 物件**：\n"
        "{\n"
        '  "coach_comment": "夥伴用自己口氣給的 2 句溫暖點評",\n'
        '  "refined_title": "更具體有力的標題建議（可與原標題相近不硬改）",\n'
        '  "refined_why_note": "更清晰的動機與衡量方向（<= 120 字）",\n'
        '  "suggested_steps": [\n'
        "    {\n"
        '      "title": "具體可控的小行動（<= 30 字）",\n'
        '      "goal_type": "monthly_experiment | keep_practice | annual_goal",\n'
        '      "category": "work_study | health | relationships | finance | self_growth | life",\n'
        '      "why_note": "1 句溫和具體執行方式（<= 80 字）",\n'
        '      "suggested_check_in_days": 30\n'
        "    }\n"
        "  ]\n"
        "}"
    )
    user_lines = [
        f"- 目標年份：{target_year}",
        f"- 原始標題：{title}",
        f"- 分類 / 類型：{category} / {goal_type}",
        f"- 原始動機：{why_note or '（尚未填寫）'}",
    ]
    if review_context:
        user_lines.append(f"- 近期年度回顧脈絡：{review_context}")
    return sys_prompt, "\n".join(user_lines)
