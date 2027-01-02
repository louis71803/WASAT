"""Pure-data constants and mappings for 6x3 Review Goals and reflection anchors."""

from __future__ import annotations

LIFE_DOMAINS: tuple[str, ...] = (
    "career_study",
    "finance_assets",
    "health_energy",
    "self_growth",
    "relationships",
    "lifestyle_mind",
)

LIFE_DOMAIN_LABELS: dict[str, str] = {
    "career_study": "職涯與學業",
    "finance_assets": "財務與資產",
    "health_energy": "健康與體態",
    "self_growth": "自我成長與技能",
    "relationships": "人際與家庭",
    "lifestyle_mind": "休閒與心靈",
}

LIFE_DOMAIN_TO_CATEGORY: dict[str, str] = {
    "career_study": "work_study",
    "finance_assets": "finance",
    "health_energy": "health",
    "self_growth": "self_growth",
    "relationships": "relationships",
    "lifestyle_mind": "life",
}

GOAL_NATURES: tuple[str, ...] = ("milestone", "habit", "exploration")

GOAL_NATURE_LABELS: dict[str, str] = {
    "milestone": "里程碑型",
    "habit": "習慣型",
    "exploration": "體驗／探索型",
}

LEGACY_CATEGORY_TO_DOMAIN: dict[str, str] = {
    "work_study": "career_study",
    "work": "career_study",
    "study": "career_study",
    "career": "career_study",
    "工作與學習": "career_study",
    "職涯": "career_study",
    "學業": "career_study",
    "finance": "finance_assets",
    "finance_assets": "finance_assets",
    "財務": "finance_assets",
    "理財": "finance_assets",
    "投資": "finance_assets",
    "health": "health_energy",
    "health_energy": "health_energy",
    "健康": "health_energy",
    "運動": "health_energy",
    "體態": "health_energy",
    "self_growth": "self_growth",
    "growth": "self_growth",
    "自我成長": "self_growth",
    "技能": "self_growth",
    "閱讀": "self_growth",
    "relationships": "relationships",
    "relationship": "relationships",
    "family": "relationships",
    "人際": "relationships",
    "關係": "relationships",
    "家庭": "relationships",
    "life": "lifestyle_mind",
    "lifestyle": "lifestyle_mind",
    "lifestyle_mind": "lifestyle_mind",
    "生活": "lifestyle_mind",
    "休閒": "lifestyle_mind",
    "心靈": "lifestyle_mind",
}

# Pure-data titles for the 12 slow-think annual workshop questions so goals/ never imports reports/.
ANNUAL_QUESTION_TITLES: dict[str, str] = {
    "A01": "最值得記下的 2–4 件大事或意外轉折",
    "A02": "沒寫在成果清單上、卻花了不少心力的重要小事",
    "A03": "讓你充實有餘力的事 vs. 反覆讓你透支的事",
    "A04": "累或卡住時真正能緩下來的做法與現實限制",
    "A05": "讓你特別安心或獲得重要支持的關係與對話",
    "A06": "人際互動中更清楚的界線與期待",
    "A07": "工作或學習上明顯更熟練、用進生活裡的投入",
    "A08": "沒完成的目標背後真正的系統原因",
    "A09": "不容易但值得的選擇與在意的核心價值",
    "A10": "用一句話形容這一年（含時間花費與優先順序落差）",
    "A11": "接下來想保留的好做法與想刪減的內耗習慣",
    "A12": "接下來一個月看得見的小嘗試與回看日",
}


def infer_life_domain(raw_category: str | None) -> str:
    """Map legacy free-text category into one of the 6 canonical life_domain values."""
    cleaned = (raw_category or "").strip()
    if cleaned in LIFE_DOMAINS:
        return cleaned
    low = cleaned.lower()
    if low in LEGACY_CATEGORY_TO_DOMAIN:
        return LEGACY_CATEGORY_TO_DOMAIN[low]
    for token, domain in LEGACY_CATEGORY_TO_DOMAIN.items():
        if token and token in low:
            return domain
    return "self_growth"


def infer_goal_nature(goal_type: str | None, linked_habit_id: int | None = None) -> str:
    """Infer goal_nature from legacy goal_type and linked_habit_id."""
    if linked_habit_id is not None or goal_type == "keep_practice":
        return "habit"
    if goal_type == "monthly_experiment":
        return "exploration"
    return "milestone"
