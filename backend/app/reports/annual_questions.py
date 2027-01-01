"""Built-in 6-group, 12-question optional annual reflection workshop catalog."""

from __future__ import annotations

from datetime import datetime
from typing import Any

STARTER_QUESTION_IDS: tuple[str, ...] = ("A01", "A03", "A07", "A11")
REFLECTION_G1_TO_G5_IDS: frozenset[str] = frozenset(f"A{i:02d}" for i in range(1, 11))

LEGACY_Q30_TO_A12: dict[str, str] = {
    "Q01": "A01",
    "Q03": "A01",
    "Q04": "A01",
    "Q02": "A02",
    "Q05": "A02",
    "Q06": "A03",
    "Q07": "A03",
    "Q08": "A03",
    "Q09": "A04",
    "Q10": "A04",
    "Q11": "A05",
    "Q12": "A05",
    "Q13": "A05",
    "Q14": "A06",
    "Q15": "A06",
    "Q16": "A07",
    "Q17": "A07",
    "Q20": "A07",
    "Q18": "A08",
    "Q19": "A08",
    "Q21": "A09",
    "Q22": "A09",
    "Q24": "A09",
    "Q23": "A10",
    "Q25": "A10",
    "Q26": "A11",
    "Q27": "A11",
    "Q28": "A12",
    "Q29": "A12",
    "Q30": "A12",
}

ANNUAL_QUESTION_GROUPS: tuple[dict[str, Any], ...] = (
    {
        "group_id": "events",
        "title": "一、真實軌跡",
        "short_title": "真實軌跡",
        "subtitle": "留下最值得記得的關鍵畫面，也看見那些安靜卻耗心力的日常片刻。",
        "starter_example": "例如：完成一個卡關很久的里程碑、某趟臨時起意的散心，或陪自己撐過低谷的平凡夜晚。",
        "questions": (
            (
                "A01",
                "{year_ref}最值得記下來的 2–4 件大事（或意外轉折）是什麼？",
                "不用按時間完美排列，先寫下腦中浮現的關鍵片段或意外驚喜即可。",
            ),
            (
                "A02",
                "有沒有一個很普通的片刻，或一件沒寫在成果清單上、卻花了不少心力的重要小事？",
                "很多真正撐起生活的重量，都藏在別人看不見的日常堅持裡。",
            ),
        ),
    },
    {
        "group_id": "energy",
        "title": "二、能量與透支",
        "short_title": "能量與透支",
        "subtitle": "看清楚什麼讓你充實有餘力、什麼反覆消耗你，留下真正有用的充電方式。",
        "starter_example": "例如：規律運動那幾週睡眠特別穩；連續熬夜或過度承諾後往往需要好幾天恢復。",
        "questions": (
            (
                "A03",
                "{year_ref}哪些事情做完讓你覺得充實有餘力？哪些事反覆讓你透支？",
                "留意不用靠意志力硬撐、卻能長期滋養你的事，以及反覆偷走電量的模式。",
            ),
            (
                "A04",
                "當你累或卡住時，什麼做法真的能讓你緩下來？有沒有一直想改卻被現實卡住的事？",
                "把有效的自我照顧留給未來的自己，也溫和看見現實條件的限制。",
            ),
        ),
    },
    {
        "group_id": "relationships",
        "title": "三、關係與連結",
        "short_title": "關係與連結",
        "subtitle": "感謝給予你安心支持的人，也梳理讓自己舒服的互動界線。",
        "starter_example": "例如：和信任的朋友深聊一場後豁然開朗；學會溫和婉拒超出負荷的請求。",
        "questions": (
            (
                "A05",
                "{year_ref}哪段關係或哪次對話讓你特別安心、或獲得了重要支持？",
                "可以是重要的人、一句剛好接住你的話，或一段變得更自在的相處。",
            ),
            (
                "A06",
                "在人際互動中，有沒有哪次經驗讓你更清楚自己的界線或期待？",
                "看清楚哪些互動讓你感到勉強，下次就能更溫和而堅定地保護自己的空間。",
            ),
        ),
    },
    {
        "group_id": "work_study",
        "title": "四、工作與學習",
        "short_title": "工作與學習",
        "subtitle": "盤點真正長在身上的熟練度，以及未完成目標背後的系統原因。",
        "starter_example": "例如：學會把大任務切成小番茄鐘；發現某些原本想做的事其實只是跟風。",
        "questions": (
            (
                "A07",
                "{year_ref}在工作或學習上，哪件事讓你明顯比一年前更熟練？哪些投入真的用進生活裡了？",
                "聚焦在真正留下來、幫你省下麻煩或打開新可能的本事與投入。",
            ),
            (
                "A08",
                "有哪些原本想做卻沒完成的目標或嘗試？真實原因是什麼（時間、做法，還是其實沒那麼想要）？",
                "只檢視系統設計與真實渴望，不責怪意志力。",
            ),
        ),
    },
    {
        "group_id": "values",
        "title": "五、價值觀與選擇",
        "short_title": "價值觀與選擇",
        "subtitle": "從不容易的決定、在意的情緒與時間金錢流向，看見你真正在乎的生活。",
        "starter_example": "例如：果斷拒絕不適合的機會很值得；對照帳本發現花在健康與好工具的錢最安心。",
        "questions": (
            (
                "A09",
                "{year_ref}哪個不容易的選擇讓你覺得值得？哪次不舒服讓你發現自己其實很在意某件事？",
                "那些讓你猶豫或卡住的瞬間，往往精準指出了你的核心價值。",
            ),
            (
                "A10",
                "如果不用拿來給別人評價，你會用哪一句話形容這一年（以及時間／花費與優先順序的落差）？",
                "對照上方收支與時間線，誠實寫給自己看就好。",
            ),
        ),
    },
    {
        "group_id": "next_steps",
        "title": "六、接下來的微調",
        "short_title": "接下來的微調",
        "subtitle": "不必砍掉重練，留下已驗證的好做法，設計一個看得見的小嘗試與回看日。",
        "starter_example": "例如：保留每週三運動、減少睡前滑手機；下個月先試 30 天並在月底回看。",
        "questions": (
            (
                "A11",
                "接下來想繼續保留哪個好做法？想減少或停止哪個內耗習慣？",
                "好的生活系統靠保留有效做法與主動刪減內耗慢慢長出來。",
            ),
            (
                "A12",
                "接下來一個月想做哪個看得見的小嘗試？打算哪一天回來看成效？",
                "越小越容易開始；寫完可直接加入下方第三層目標並一鍵寫入回看提醒。",
            ),
        ),
    },
)


def format_year_ref(review_year: int, current_year: int | None = None) -> str:
    """Return natural Chinese year phrasing relative to the current wall-clock year."""
    now_y = current_year if current_year is not None else datetime.now().year
    if review_year == now_y - 1:
        return f"去年（{review_year}）"
    if review_year == now_y:
        return f"今年（{review_year}）"
    return f"{review_year} 年"


def format_question_for_year(
    text: str,
    review_year: int,
    current_year: int | None = None,
) -> str:
    """Replace `{year_ref}` placeholder in question text with natural phrasing."""
    return text.replace("{year_ref}", format_year_ref(review_year, current_year))


def get_annual_questions_catalog(
    review_year: int | None = None,
    current_year: int | None = None,
) -> dict[str, Any]:
    """Return full 6-group / 12-question catalog with dynamic year wording and 4-question starter."""
    now_y = current_year if current_year is not None else datetime.now().year
    target_y = review_year if review_year is not None else now_y
    starter_set = set(STARTER_QUESTION_IDS)
    groups: list[dict[str, Any]] = []
    for grp in ANNUAL_QUESTION_GROUPS:
        q_items = [
            {
                "id": qid,
                "group_id": grp["group_id"],
                "title": format_question_for_year(title, target_y, now_y),
                "hint": hint,
                "is_starter": qid in starter_set,
            }
            for qid, title, hint in grp["questions"]
        ]
        groups.append(
            {
                "group_id": grp["group_id"],
                "title": grp["title"],
                "subtitle": grp["subtitle"],
                "starter_example": grp["starter_example"],
                "questions": q_items,
            }
        )
    return {
        "total_questions": sum(len(g["questions"]) for g in groups),
        "starter_question_ids": list(STARTER_QUESTION_IDS),
        "groups": groups,
    }


def get_question_title_map(
    review_year: int | None = None,
    current_year: int | None = None,
) -> dict[str, str]:
    """Return {question_id: formatted_title} lookup dictionary for prompts and Markdown export."""
    now_y = current_year if current_year is not None else datetime.now().year
    target_y = review_year if review_year is not None else now_y
    return {
        qid: format_question_for_year(title, target_y, now_y)
        for grp in ANNUAL_QUESTION_GROUPS
        for qid, title, _ in grp["questions"]
    }
