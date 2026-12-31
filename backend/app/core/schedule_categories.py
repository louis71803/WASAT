"""Zero-dependency smart schedule category classifier (pure standard library).

Lives in `app.core` so `core/migrations.py`, `scheduler/`, `integrations/google/`,
and `agent/` can all import it without violating the module dependency matrix.
"""

import re

STANDARD_SCHEDULE_CATEGORIES: tuple[str, ...] = (
    "學習與研究",
    "工作與開發",
    "社團與聚會",
    "運動健身",
    "留學與行政",
    "生活與日常",
    "休閒娛樂",
)

GENERIC_CATEGORY_VALUES: frozenset[str] = frozenset(
    {"", "general", "default", "none", "other", "未分類"}
)

# Rule order is intentional: specific social/fitness/admin events match before
# broader academic/work terms (e.g., "GDG 期末聚會" -> "社團與聚會").
_CATEGORY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "社團與聚會",
        re.compile(
            r"(?:(?<![a-z0-9])(?:gdg|matching)(?![a-z0-9])|"
            r"聚會|社團|聚餐|派對|聯誼|同學會|尾牙|迎新|社課|茶會|餐敘|飯局|約吃)",
            re.IGNORECASE,
        ),
    ),
    (
        "運動健身",
        re.compile(
            r"(?:健身|重訓|羽球|籃球|排球|爬山|登山|步道|跑步|慢跑|游泳|瑜伽|有氧|深蹲|運動|練背|練腿|腹肌)",
            re.IGNORECASE,
        ),
    ),
    (
        "留學與行政",
        re.compile(
            r"(?:留學|語校|保單|保險|簽證|護照|機票|銀行|匯款|行政|申請|繳費|報稅|寄給|公證|體檢)",
            re.IGNORECASE,
        ),
    ),
    (
        "學習與研究",
        re.compile(
            r"(?:(?<![a-z0-9])(?:paper|study|lecture|class)(?![a-z0-9])|"
            r"論文|英文|讀書|閱讀|課程|上課|期中|期末|考試|測驗|作業|實驗室|研究|自習|書單|說理|哈利波特)",
            re.IGNORECASE,
        ),
    ),
    (
        "工作與開發",
        re.compile(
            r"(?:(?<![a-z0-9])(?:debug|coding|meeting|work|sync|standup|jd)(?![a-z0-9])|"
            r"開發|程式|寫碼|會議|實習|面試|獵頭|履歷|職缺|專案|部署)",
            re.IGNORECASE,
        ),
    ),
    (
        "生活與日常",
        re.compile(
            r"(?:看醫生|牙醫|回診|採買|買菜|超市|打掃|洗衣|整理|領包裹|理髮|修車|家事)",
            re.IGNORECASE,
        ),
    ),
    (
        "休閒娛樂",
        re.compile(
            r"(?:電影|遊戲|桌遊|動畫|新番|追劇|旅遊|出遊|逛街|看展|音樂會|演唱會|咖啡廳|披薩)",
            re.IGNORECASE,
        ),
    ),
)


def is_generic_schedule_category(category: str | None) -> bool:
    """Return True when category is empty or a generic uncategorized placeholder."""
    if category is None:
        return True
    return category.strip().lower() in GENERIC_CATEGORY_VALUES


def infer_schedule_category(
    title: str,
    description: str = "",
    explicit_category: str | None = None,
) -> str:
    """Infer a concise Chinese schedule category without LLM cost.

    Preserves any non-generic explicit category verbatim. When no keyword matches,
    falls back to `"general"` for full backward compatibility with existing tests.
    """
    if explicit_category is not None and not is_generic_schedule_category(explicit_category):
        return explicit_category.strip()

    combined = f"{title or ''} {description or ''}".strip()
    if not combined:
        return "general"

    for category_name, pattern in _CATEGORY_PATTERNS:
        if pattern.search(combined):
            return category_name

    return "general"


__all__ = [
    "GENERIC_CATEGORY_VALUES",
    "STANDARD_SCHEDULE_CATEGORIES",
    "infer_schedule_category",
    "is_generic_schedule_category",
]
