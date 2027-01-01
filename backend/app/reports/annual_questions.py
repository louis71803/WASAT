"""Built-in 6-group, 30-question optional annual reflection workshop catalog."""

from __future__ import annotations

from typing import Any

STARTER_QUESTION_IDS: tuple[str, ...] = ("Q01", "Q08", "Q13", "Q22", "Q26", "Q30")

ANNUAL_QUESTION_GROUPS: tuple[dict[str, Any], ...] = (
    {
        "group_id": "turning_points",
        "title": "一、回看今年的重要時刻",
        "subtitle": "把這一年拆成畫面，先記住最值得留下的轉折與片段。",
        "starter_example": "例如：三月完成一個卡關很久的里程碑、秋天獨自出門散心後找回節奏。",
        "questions": (
            ("Q01", "如果用三個關鍵字或一句話形容今年，你會怎麼命名這一年？", "不用追求完整，直覺浮現的第一個感覺往往最真實。"),
            ("Q02", "今年最讓你感到驕傲或踏實的 1–3 個時刻是什麼？", "可以是大事，也可以是撐過某段低谷的小堅持。"),
            ("Q03", "今年發生過哪些意料之外的轉折或驚喜？", "哪些計畫被打亂，卻意外帶你去到不錯的地方？"),
            ("Q04", "今年最困難或最卡關的一段時期是什麼？當時你是怎麼走過來的？", "回頭看，你最感謝當時的自己做對了哪一件事？"),
            ("Q05", "如果可以對今年 1 月 1 日的自己說一句話，你想告訴他什麼？", "把今年才懂的體悟送回年初的自己。"),
        ),
    },
    {
        "group_id": "energy_rhythm",
        "title": "二、能量、健康與生活節奏",
        "subtitle": "分辨什麼在為你充電、什麼在悄悄消耗你。",
        "starter_example": "例如：固定運動那幾週睡眠特別穩；連續熬夜趕工後會情緒低落好幾天。",
        "questions": (
            ("Q06", "今年哪些日常習慣或活動，做完總是讓你精神變好？", "留意那些不用靠意志力硬撐、卻能長期滋養你的事。"),
            ("Q07", "今年最常偷走你能量或讓你內耗的事情是什麼？", "是某種作息、過度承諾、還是停不下來的滑手機？"),
            ("Q08", "回顧身體健康、睡眠與運動狀況，今年給自己打幾分？為什麼？", "可對照系統統計的運動與習慣天數，溫和盤點而非自責。"),
            ("Q09", "今年你在壓力大或情緒低落時，最有效的自我照顧方式是什麼？", "把真正有用的急救方法記錄下來，留給明年的自己。"),
            ("Q10", "理想中的普通一天應該長什麼樣子？今年離它有多近？", "描述一個具體可落地的早中晚節奏。"),
        ),
    },
    {
        "group_id": "work_growth",
        "title": "三、工作、學業與能力成長",
        "subtitle": "盤點真正累積下來的本事與值得調整的投入方向。",
        "starter_example": "例如：學會把大任務切成小番茄鐘；發現某些低槓桿雜務佔掉太多時間。",
        "questions": (
            ("Q11", "今年你在專業、學業或個人專案上最大的突破是什麼？", "哪些成果是因為你持續投入才長出來的？"),
            ("Q12", "今年新學會了什麼技能、思維方式或工具？", "它實際幫你省下了什麼麻煩，或打開了什麼新可能？"),
            ("Q13", "今年哪些目標沒有達成？如果只怪「系統設計」不怪意志力，問題出在哪？", "是預估太樂觀、優先級錯置、還是目標本身已經不適合你？"),
            ("Q14", "今年你花了很多時間、事後卻覺得不太值得投入的是什麼？", "看清楚低回報的坑，明年就能更果斷說不。"),
            ("Q15", "明年最想深耕的 1–2 項核心能力或關鍵專案是什麼？", "挑出真正能拉開差距的少數關鍵事。"),
        ),
    },
    {
        "group_id": "relationships",
        "title": "四、人際、連結與自我邊界",
        "subtitle": "感謝重要的人，也整理讓自己舒服的相處距離。",
        "starter_example": "例如：和老友固定聚餐很療癒；學會婉拒超出負荷的臨時請求。",
        "questions": (
            ("Q16", "今年最想感謝的人是誰？他們做過哪件讓你記在心裡的事？", "也許可以順手傳一封簡短的訊息謝謝對方。"),
            ("Q17", "今年有哪些關係變深了，或認識了哪些讓你有啟發的新朋友？", "是什麼共同話題或互動方式拉近了彼此？"),
            ("Q18", "今年有沒有讓你感到委屈、勉強或界線模糊的人際互動？", "下一次遇到類似情境，你想怎麼溫和而堅定地表達？"),
            ("Q19", "今年你在獨處與社交之間的比例舒服嗎？", "你需要更多高品質陪伴，還是更多不被打擾的留白？"),
            ("Q20", "明年想多花時間陪伴或主動聯繫的 1–3 位重要對象是誰？", "具體寫下一個明年想一起做的活動。"),
        ),
    },
    {
        "group_id": "finance_resources",
        "title": "五、金錢、資源與選擇價值",
        "subtitle": "對照真實帳本，看看金錢有沒有流向你真正在乎的生活。",
        "starter_example": "例如：花在健康與好工具的錢很值得；衝動網購其實多發生在壓力大的深夜。",
        "questions": (
            ("Q21", "看完全年收支與前五大消費，有哪一項比例最讓你意外？", "對照上方 Firefly 精算數據，記錄你的直觀感受。"),
            ("Q22", "今年「花得最值得、幸福感最高」的前 3 筆花費或投資是什麼？", "這代表你真正重視的價值觀與生活品質。"),
            ("Q23", "今年有沒有事後覺得後悔或重複浪費的支出模式？", "想想背後觸發的情境，如何用簡單規則提前擋掉？"),
            ("Q24", "回顧今年的儲蓄率、緊急預備金與投資部位，你的安全感足夠嗎？", "不需要和別人比，只問自己睡得安不安穩。"),
            ("Q25", "明年在理財、預算或資產配置上，最想做好哪一件小改變？", "例如：固定每月檢視一次投資快照、或替大額目標預留專款。"),
        ),
    },
    {
        "group_id": "next_year_system",
        "title": "六、明年方向、保留做法與回看承諾",
        "subtitle": "不立空泛宏願，只留下帶得走的系統與一個回看日期。",
        "starter_example": "例如：保留每週三晚間運動；下月先試 23:30 放手機；明年 6/30 回看這份筆記。",
        "questions": (
            ("Q26", "今年已經驗證有效、明年一定要「繼續保留」的 1–3 個好做法是什麼？", "好系統靠保留與微調，不必每年砍掉重練。"),
            ("Q27", "明年你想正式放下、不再勉強自己追求的是什麼？", "主動刪減清單，才能替真正重要的事騰出空間。"),
            ("Q28", "接下來這一個月，你想先做哪一個最小、無痛的新實驗？", "越小越容易啟動，先跑 30 天看看身體與生活回饋。"),
            ("Q29", "如果明年只能達成 1–3 個核心年度目標，它們分別是什麼？為什麼重要？", "寫完可直接加入下方「跨年目標閉環」，讓每個月回顧自動陪你微調。"),
            ("Q30", "替未來的自己訂一個「回看日」（例如 6 月底或年底），那天你想確認什麼？", "寫完可一鍵排進 W.A.S.A.T. 提醒與 Google Tasks，準時寄給未來的自己。"),
        ),
    },
)


def get_annual_questions_catalog() -> dict[str, Any]:
    """Return full 6-group / 30-question catalog with starter 6-question metadata."""
    starter_set = set(STARTER_QUESTION_IDS)
    groups: list[dict[str, Any]] = []
    for grp in ANNUAL_QUESTION_GROUPS:
        q_items = [
            {
                "id": qid,
                "group_id": grp["group_id"],
                "title": title,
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


def get_question_title_map() -> dict[str, str]:
    """Return {question_id: title} lookup dictionary for prompts and Markdown export."""
    return {
        qid: title
        for grp in ANNUAL_QUESTION_GROUPS
        for qid, title, _ in grp["questions"]
    }
