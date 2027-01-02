"""Goal Coach prompt builder for nested 1-North-Star + 1..3 child actions."""

from __future__ import annotations


def build_goal_coach_prompts(
    persona_md: str,
    *,
    target_year: int,
    title: str,
    category: str,
    goal_type: str,
    why_note: str,
    review_context: str,
    life_domain: str = "self_growth",
) -> tuple[str, str]:
    """Build prompts asking Goal Coach for 1 North Star parent + 1..3 nested child actions."""
    sys_prompt = (
        f"{persona_md}\n\n"
        "## Goal Coach Task (Parent-Child Tree)\n"
        "使用者正在設定年度目標（可能偏結果型或抽象）。\n"
        "請以你的人設口吻溫柔肯定他的願望，並整理成**巢狀母子結構**：\n"
        "- **1 個聚焦的頂層年度母目標（parent_suggestion / North Star）**\n"
        "- **1–3 個掛在這個母目標底下的不同時間線子行動（suggested_children）**，每項標明執行性質：\n"
        "  - `milestone`（階段里程碑，有明確交付或次數）\n"
        "  - `habit`（持續養成習慣，可綁定習慣打卡）\n"
        "  - `exploration`（輕量體驗／探索嘗試，例如嘗試 3 次）\n"
        "**嚴禁把同一個目標拆成多張平級獨立目標！** 所有子行動都必須隸屬於這個唯一母目標。\n"
        "請輸出**唯一一個合法 JSON 物件**：\n"
        "{\n"
        '  "coach_comment": "夥伴用自己口氣給的 2 句溫暖點評",\n'
        '  "parent_suggestion": {\n'
        '    "title": "聚焦的年度母目標標題（<= 40 字，保留原意不硬改）",\n'
        '    "why_note": "更清晰的初衷與衡量方向（<= 140 字）",\n'
        '    "life_domain": "career_study | finance_assets | health_energy | self_growth | relationships | lifestyle_mind",\n'
        '    "goal_nature": "milestone | habit | exploration"\n'
        "  },\n"
        '  "suggested_children": [\n'
        "    {\n"
        '      "title": "具體可控的子行動（<= 30 字）",\n'
        '      "goal_nature": "milestone | habit | exploration",\n'
        '      "goal_type": "monthly_experiment | keep_practice | annual_goal",\n'
        '      "why_note": "1 句溫和具體執行方式（<= 80 字）",\n'
        '      "progress_target": 1,\n'
        '      "suggested_check_in_days": 30\n'
        "    }\n"
        "  ]\n"
        "}"
    )
    user_lines = [
        f"- 目標年份：{target_year}",
        f"- 原始標題：{title}",
        f"- 領域 / 分類 / 類型：{life_domain} / {category} / {goal_type}",
        f"- 原始動機：{why_note or '（尚未填寫）'}",
    ]
    if review_context:
        user_lines.append(f"- 慢想自省與年度回顧錨點脈絡：\n{review_context}")
    return sys_prompt, "\n".join(user_lines)
