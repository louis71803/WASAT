"""Native System One (/v1/systemone) parallel question adapters for Gate 1, Gate 2, and Gate 3."""

from __future__ import annotations

import time
from typing import Any

from app.decision.schemas import (
    DeskScheduleVerdict,
    ForgetConsentVerdict,
    MoodEnergy,
    TurnDecision,
)
from app.llm.decision_client import call_systemone

GATE1_NOUL_THRESHOLD = 0.55
GATE2_CONSENT_THRESHOLD = 0.90
GATE3_DESK_HIGH_THRESHOLD = 0.70
GATE3_AWAY_LOW_THRESHOLD = 0.30

_DOMAIN_SPECS: tuple[tuple[str, str, str, str], ...] = (
    ("finance", "是否涉及消費記帳、查帳、修改交易、轉帳或預算？", "提及消費金額、發票記帳、查詢花費、修改交易或財務管理", "未涉及任何記帳或財務操作"),
    ("schedule", "是否涉及行事曆排程、待辦、提醒、改時間、番茄鐘，或回報已完成某件事？", "要求新增、查詢、修改、完成或刪除行程待辦、操作番茄鐘，或使用者回報已完成、已寄出、已發給、已處理某件事情（可能對應待辦清單需要呼叫工具勾選完成）", "未涉及行程、待辦、完工回報或番茄鐘"),
    ("habit", "是否涉及習慣打卡、建立或查詢運動閱讀等習慣進度？", "回報完成追蹤習慣（如運動、閱讀、喝水習慣）或查詢／新增習慣", "未涉及習慣打卡或習慣管理"),
    ("attachment", "是否涉及釘選保護檔案或查詢過去上傳的圖片與 PDF？", "要求釘選保留重要檔案、修改附件分類或翻找過往上傳圖片／PDF", "未涉及附件釘選或查檔"),
    ("forget", "是否要求永久遺忘／刪除記憶或確認執行遺忘計畫？", "要求系統遺忘某人／某事，或正在回覆確認安全遺忘計畫", "未涉及記憶遺忘或刪除"),
    ("diary", "是否要求寫日記或搜尋過去的個人日記？", "要求記錄個人日記／心情日誌，或翻找過去日記內容", "未涉及寫日記或查日記"),
    ("profile", "是否交代長期個人偏好、慣用規則或桌前／外出關鍵字？", "明確要求記住或刪除長期偏好、預設帳戶或桌前勿擾規則", "僅為一次性對話，未交代長期規則"),
    ("notification", "是否在回報已完成或略過剛收到的提醒通知？", "自然提及剛喝完水、伸展完或略過系統剛發的提醒通知", "未回應任何待處理通知"),
    ("memory_search", "是否明確要求翻找更早以前的歷史對話紀錄？", "明確詢問之前聊過什麼、要求搜尋過去對話脈絡", "不需要主動翻找歷史對話工具"),
    ("web_search", "是否需要連網搜尋最新資訊、新聞、推薦、查證或讀取網頁？", "詢問即時新聞、最新社群討論、天氣／電影／景點／餐廳推薦、最新套件版本語法、查證事實或貼網址要求幫忙看網頁", "不需要連網搜尋或讀取外部網頁"),
    ("goal", "是否涉及年度目標、母目標、里程碑進度查詢、新增或調整，或回看慢想自省與年度總結信？", "詢問今年目標進度、要求新增或調整年度目標／子行動、或對照年度慢想自省調整方向", "未涉及年度目標或慢想反思檢視"),
)
_MOOD_CRITERIA: tuple[str, ...] = ("壓力焦慮或煩躁", "疲憊低落或沒精神", "平靜中性日常", "愉快輕鬆或開玩笑")
_MOOD_KEYS: tuple[MoodEnergy, ...] = ("stressed", "tired_low", "neutral", "playful")
_MOOD_TONE_HINTS: dict[MoodEnergy, str] = {
    "stressed": "使用者壓力較大，語氣務實穩定、減少說教",
    "tired_low": "使用者略顯疲憊，先溫柔承接安慰，勿催促待辦",
    "neutral": "",
    "playful": "",
}


def _extract_noul_prob(raw_ans: Any) -> float | None:
    if isinstance(raw_ans, bool):
        return 1.0 if raw_ans else 0.0
    if isinstance(raw_ans, (int, float)):
        return max(0.0, min(1.0, float(raw_ans)))
    if isinstance(raw_ans, dict):
        for key in ("noul", "probability", "true", "score"):
            val = raw_ans.get(key)
            if isinstance(val, (int, float)):
                return max(0.0, min(1.0, float(val)))
        if isinstance(raw_ans.get("answer"), bool):
            return 1.0 if raw_ans["answer"] else 0.0
    return None


def _extract_mood_energy(raw_ans: Any) -> MoodEnergy:
    if isinstance(raw_ans, dict):
        probs = raw_ans.get("probabilities") or raw_ans.get("scores")
        if isinstance(probs, list) and len(probs) == 4:
            try:
                floats = [float(x) for x in probs]
                return _MOOD_KEYS[max(range(4), key=lambda i: floats[i])]
            except (TypeError, ValueError):
                pass
        dist = raw_ans.get("distribution")
        if isinstance(dist, dict):
            best = max(dist.items(), key=lambda kv: float(kv[1]), default=("", 0.0))[0]
            if best in _MOOD_CRITERIA:
                return _MOOD_KEYS[_MOOD_CRITERIA.index(best)]
        choice = str(raw_ans.get("choice") or raw_ans.get("answer") or "").strip()
        if choice in _MOOD_CRITERIA:
            return _MOOD_KEYS[_MOOD_CRITERIA.index(choice)]
        raw_score = raw_ans.get("score")
    elif isinstance(raw_ans, (int, float)):
        raw_score = raw_ans
    else:
        return "neutral"

    if isinstance(raw_score, (int, float)):
        val = float(raw_score)
        if 0.0 <= val <= 1.0:
            return _MOOD_KEYS[0 if val < 0.25 else (1 if val < 0.50 else (2 if val < 0.75 else 3))]
        return _MOOD_KEYS[max(0, min(3, round(val)))]
    return "neutral"


async def run_turn_routing_systemone(
    base_url: str, api_key: str, model: str, *,
    user_text: str, recent_summary: str = "", active_locks_hint: str = "",
    disabled_domains: set[str] | None = None, timeout: float = 4.0,
) -> TurnDecision:
    """Gate 1 via single parallel /v1/systemone call (zero output tokens)."""
    started = time.perf_counter()
    parts = [p for p in (
        f"近期對話：\n{recent_summary.strip()[:500]}" if recent_summary.strip() else "",
        f"活躍狀態：{active_locks_hint.strip()[:240]}" if active_locks_hint.strip() else "",
        f"使用者本輪訊息：\n{(user_text or '').strip()[:600]}",
    ) if p]
    blocked = disabled_domains or set()
    questions: dict[str, Any] = {
        f"domain_{dom}": {"type": "noul", "instructions": instr, "criteria": {"true": t_c, "false": f_c}}
        for dom, instr, t_c, f_c in _DOMAIN_SPECS if dom not in blocked
    }
    questions["needs_memory_recall"] = {
        "type": "noul",
        "instructions": "回答本句是否需要檢索當前對話以外的歷史記憶或過往日記？",
        "criteria": {"true": "提及過去人物、過往事件、舊約定或需要長期背景回憶", "false": "單純指令、日常記帳／排程操作或一般即時閒聊"},
    }
    questions["user_energy_mood"] = {
        "type": "score",
        "instructions": "評估使用者目前的心理能量與情緒狀態。",
        "criteria": list(_MOOD_CRITERIA),
    }

    answers = await call_systemone(
        base_url=base_url, api_key=api_key, model=model, state="\n\n".join(parts), questions=questions, timeout=timeout
    )
    ms = int((time.perf_counter() - started) * 1000)

    selected: list[str] = []
    certainties: list[float] = []
    for dom, _, _, _ in _DOMAIN_SPECS:
        if dom in blocked:
            continue
        prob = _extract_noul_prob(answers.get(f"domain_{dom}"))
        if prob is not None:
            certainties.append(max(prob, 1.0 - prob))
            if prob >= GATE1_NOUL_THRESHOLD:
                selected.append(dom)

    recall_prob = _extract_noul_prob(answers.get("needs_memory_recall"))
    if recall_prob is not None:
        certainties.append(max(recall_prob, 1.0 - recall_prob))
    mood = _extract_mood_energy(answers.get("user_energy_mood"))
    avg_conf = (sum(certainties) / len(certainties)) if certainties else 0.0
    return TurnDecision(
        tool_domains=selected,
        needs_memory_recall=True if recall_prob is None else (recall_prob >= GATE1_NOUL_THRESHOLD),
        user_mood_energy=mood,
        tone_hint=_MOOD_TONE_HINTS[mood],
        target_file_categories=[],
        confidence=max(0.0, min(1.0, avg_conf)),
        used_fallback=False,
        latency_ms=ms,
    )


async def run_forget_consent_systemone(
    base_url: str, api_key: str, model: str, *,
    user_message: str, scope_summary: str, timeout: float = 4.0,
) -> ForgetConsentVerdict:
    """Gate 2 via /v1/systemone single noul question (>= 0.90 required)."""
    started = time.perf_counter()
    state = f"待遺忘範圍：{(scope_summary or '').strip()[:200]}\n使用者回覆：{(user_message or '').strip()[:400]}"
    questions = {
        "is_unambiguous_consent": {
            "type": "noul",
            "instructions": "判斷使用者的回覆是否為明確、完整、無歧義地同意立即執行不可逆的永久遺忘。",
            "criteria": {"true": "明確完整且無歧義地同意永久遺忘整個計畫", "false": "沉默、猶豫、反問、含糊、開玩笑或只同意一半"},
        }
    }
    answers = await call_systemone(base_url=base_url, api_key=api_key, model=model, state=state, questions=questions, timeout=timeout)
    ms = int((time.perf_counter() - started) * 1000)
    prob = _extract_noul_prob(answers.get("is_unambiguous_consent"))
    if prob is None:
        return ForgetConsentVerdict(used_fallback=True, latency_ms=ms)
    return ForgetConsentVerdict(
        is_unambiguous_consent=prob >= GATE2_CONSENT_THRESHOLD,
        confidence=prob, reason=f"systemone noul={prob:.2f}", used_fallback=False, latency_ms=ms,
    )


async def run_desk_schedule_systemone(
    base_url: str, api_key: str, model: str, *,
    title: str, description: str = "", timeout: float = 4.0,
) -> DeskScheduleVerdict:
    """Gate 3 via /v1/systemone single noul question for unknown active schedule titles."""
    started = time.perf_counter()
    state = f"進行中行程標題：{(title or '').strip()[:120]}\n備註：{(description or '').strip()[:200] or '無'}"
    questions = {
        "is_desk_work": {
            "type": "noul",
            "instructions": "判斷此進行中行程期間，使用者是否高度可能坐在電腦／書桌前且適合收到喝水護眼提醒。",
            "criteria": {
                "true": "高度可能坐在電腦前工作、讀書、寫程式、報 paper、準備簡報或自習，適合收到喝水護眼微休息提醒",
                "false": "外出移動、運動打球、聚餐、逛街、看醫生、搭車、旅遊或社團戶外活動",
            },
        }
    }
    answers = await call_systemone(base_url=base_url, api_key=api_key, model=model, state=state, questions=questions, timeout=timeout)
    ms = int((time.perf_counter() - started) * 1000)
    prob = _extract_noul_prob(answers.get("is_desk_work"))
    if prob is None:
        return DeskScheduleVerdict(used_fallback=True, latency_ms=ms)
    if prob >= GATE3_DESK_HIGH_THRESHOLD:
        return DeskScheduleVerdict(is_desk_work=True, confidence=prob, reason=f"systemone desk p={prob:.2f}", latency_ms=ms)
    if prob <= GATE3_AWAY_LOW_THRESHOLD:
        return DeskScheduleVerdict(is_desk_work=False, confidence=1.0 - prob, reason=f"systemone away p={1.0 - prob:.2f}", latency_ms=ms)
    return DeskScheduleVerdict(is_desk_work=False, confidence=max(prob, 1.0 - prob), reason=f"systemone uncertain p={prob:.2f}", latency_ms=ms)
