"""Structured user-facing tool receipts and inner-memo formatting for LLM tool turns."""

from __future__ import annotations

import json
from typing import Any, Literal

from pydantic import BaseModel

MAX_RECEIPT_LABEL_CHARS = 28
MAX_RECEIPT_DETAIL_CHARS = 60

_QUERY_OR_PASS_THROUGH_TOOLS: frozenset[str] = frozenset({
    "list_schedules", "query_finance", "list_recent_transactions", "get_finance_options",
    "search_memory", "search_diary", "list_attachments", "list_habits", "get_habit_history",
    "get_goals_and_reflection_anchor", "get_pomodoro_status", "plan_forget_memory",
    "execute_forget_plan", "send_attachment", "send_sticker", "web_search", "read_webpage",
})
_CONCISE_TONE_QUERY_TOOLS: frozenset[str] = frozenset({
    "list_schedules", "query_finance", "list_recent_transactions", "search_memory",
    "search_diary", "list_attachments", "list_habits", "get_habit_history",
    "get_goals_and_reflection_anchor", "get_pomodoro_status",
})
_ERROR_STATUSES: frozenset[str] = frozenset({
    "error", "not_found", "exists", "rejected_same_turn", "rejected_by_decision_guard", "anchor_read_required",
})
_WRITE_LABELS: dict[str, str] = {
    "propose_transaction": "已建立記帳草稿", "confirm_transaction": "已完成入帳",
    "cancel_transaction_draft": "已取消記帳草稿", "update_transaction": "已更新交易紀錄",
    "create_schedule": "已新增排程/待辦", "update_schedule": "已更新排程/待辦",
    "complete_schedule": "已標記完成", "delete_schedule": "已刪除排程/待辦",
    "start_pomodoro": "已啟動番茄鐘", "log_habit": "已完成習慣打卡",
    "create_habit": "已建立新習慣", "create_review_goal": "已新增年度目標",
    "update_review_goal": "已更新年度目標", "write_diary": "已記錄至日記",
    "pin_attachment": "已更新檔案釘選保護", "acknowledge_notification": "已核銷通知提醒",
    "save_user_preference": "已更新長期偏好", "delete_user_preference": "已移除長期偏好",
}


class ToolReceipt(BaseModel):
    """Compact human-readable receipt shown alongside assistant replies."""

    tool: str
    status: Literal["ok", "error"]
    label: str
    detail: str = ""


def _clip(text: str, limit: int) -> str:
    clean = " ".join(text.split())
    return clean if len(clean) <= limit else clean[: max(1, limit - 1)].rstrip() + "…"


def _fmt_amount(val: Any) -> str:
    try:
        num = float(val)
    except (TypeError, ValueError):
        return str(val or "").strip()
    return str(int(num)) if num.is_integer() else f"{num:g}"


def _parse_json(raw: str) -> dict[str, Any] | None:
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except (json.JSONDecodeError, TypeError):
        return None


def _is_error_payload(data: dict[str, Any]) -> bool:
    return bool(data.get("error")) or data.get("ok") is False or str(data.get("status") or "").lower() in _ERROR_STATUSES


def _dict_of(data: dict[str, Any], key: str) -> dict[str, Any]:
    val = data.get(key)
    return val if isinstance(val, dict) else {}


def _extract_detail(tool_name: str, args: dict[str, Any], data: dict[str, Any]) -> str:
    if tool_name in ("propose_transaction", "confirm_transaction", "cancel_transaction_draft"):
        draft = _dict_of(data, "draft")
        title = str(draft.get("title") or args.get("title") or "").strip()
        if tool_name == "cancel_transaction_draft":
            return title or f"#{draft.get('id') or args.get('draft_id', '')}"
        amt = _fmt_amount(draft.get("amount", args.get("amount", "")))
        cur = str(draft.get("currency") or args.get("currency") or "").strip()
        return f"{title} · {amt} {cur}".strip(" ·")
    if tool_name == "update_transaction":
        tx = _dict_of(data, "transaction")
        title = str(tx.get("title") or args.get("title") or f"#{args.get('tx_id', '')}").strip()
        amt = _fmt_amount(tx["amount"]) if "amount" in tx else ""
        cur = str(tx.get("currency") or "").strip()
        return f"{title} · {amt} {cur}".strip(" ·") if amt else title
    if tool_name == "create_schedule":
        title = str(data.get("title") or args.get("title") or "").strip()
        t_raw = str(data.get("start_at") or data.get("remind_at") or args.get("start_at") or "").strip()
        t_short = t_raw[:16].replace("T", " ") if t_raw else ""
        return f"{title} ({t_short})" if (title and t_short) else title
    if tool_name in ("update_schedule", "complete_schedule"):
        return str(_dict_of(data, "item").get("title") or args.get("title") or f"#{args.get('item_id', '')}").strip()
    if tool_name == "delete_schedule":
        return str(_dict_of(data, "deleted_item").get("title") or f"#{args.get('item_id', '')}").strip()
    if tool_name == "start_pomodoro":
        title = str(data.get("task_title") or args.get("task_title") or "專注時段").strip()
        mins = max(1, round(int(data.get("duration_sec") or args.get("duration_sec") or 1500) / 60))
        return f"{title} · {mins}m"
    if tool_name == "log_habit":
        log = _dict_of(data, "log")
        name = str(log.get("habit_name") or args.get("habit_name") or "").strip()
        amt_raw = data.get("amount_logged")
        unit = str(data.get("unit") or "").strip()
        amt_txt = f"+{_fmt_amount(amt_raw)}{unit}" if amt_raw is not None else ""
        summ = str(data.get("summary") or "").strip()
        t_prog, t_targ = data.get("total_progress"), data.get("total_target")
        prog_txt = f"總進度 {_fmt_amount(t_prog)}/{_fmt_amount(t_targ)}" if t_targ else ""
        streak = log.get("current_streak")
        parts = [p for p in (name, amt_txt, prog_txt or (f"連續 {streak}" if streak is not None else ""), summ) if p]
        return " · ".join(parts)
    if tool_name == "create_habit":
        return str(_dict_of(data, "habit").get("name") or args.get("name") or "").strip()
    if tool_name in ("create_review_goal", "update_review_goal"):
        goal = _dict_of(data, "goal")
        title = str(goal.get("title") or args.get("title") or f"#{args.get('goal_id', '')}").strip()
        status_v = str(goal.get("status") or "").strip()
        return f"{title} ({status_v})" if (title and status_v and tool_name == "update_review_goal") else title
    if tool_name == "write_diary":
        entry = _dict_of(data, "entry")
        return str(entry.get("title") or entry.get("entry_date") or args.get("title") or "").strip()
    if tool_name == "pin_attachment":
        return str(data.get("filename") or f"#{data.get('id', '')}").strip()
    if tool_name == "acknowledge_notification":
        return str(_dict_of(data, "notification").get("title") or args.get("keyword") or "").strip()
    if tool_name in ("save_user_preference", "delete_user_preference"):
        fact = _dict_of(data, "fact")
        return str(fact.get("fact_key") or data.get("policy_key") or data.get("fact_key") or args.get("fact_key") or "")
    return ""


def build_tool_receipt(tool_name: str, args: dict[str, Any], raw_result_str: str) -> ToolReceipt | None:
    """Build a compact human-readable ToolReceipt for state-mutating tools; None for read-only tools."""
    if tool_name not in _WRITE_LABELS:
        return None
    data = _parse_json(raw_result_str)
    if data is None:
        return None
    if _is_error_payload(data):
        err = str(data.get("error") or data.get("message") or "執行失敗").strip()
        return ToolReceipt(
            tool=tool_name, status="error",
            label=_clip(_WRITE_LABELS[tool_name], MAX_RECEIPT_LABEL_CHARS),
            detail=_clip(err, MAX_RECEIPT_DETAIL_CHARS),
        )
    return ToolReceipt(
        tool=tool_name, status="ok",
        label=_clip(_WRITE_LABELS[tool_name], MAX_RECEIPT_LABEL_CHARS),
        detail=_clip(_extract_detail(tool_name, args, data), MAX_RECEIPT_DETAIL_CHARS),
    )


def _count_query_items(data: dict[str, Any]) -> int | None:
    for key in ("items", "transactions", "habits", "attachments", "hits", "entries"):
        if isinstance(data.get(key), list):
            return len(data[key])
    return int(data["count"]) if isinstance(data.get("count"), int) else None


def format_tool_result_for_llm(tool_name: str, args: dict[str, Any], raw_result_str: str) -> str:
    """Wrap write tool outputs into natural inner memos while preserving query data and warnings."""
    data = _parse_json(raw_result_str)
    if tool_name in _QUERY_OR_PASS_THROUGH_TOOLS or tool_name not in _WRITE_LABELS:
        if tool_name in _CONCISE_TONE_QUERY_TOOLS and data is not None and not _is_error_payload(data):
            cnt = _count_query_items(data)
            if cnt is None or cnt <= 2:
                return f"{raw_result_str}\n（語氣備忘：資料量精簡，請直接用自然口語轉述重點即可，不必套用官腔報表。）"
        return raw_result_str

    if data is None or _is_error_payload(data):
        return f"[內部動作備忘 · {tool_name} · 未完成] {raw_result_str}"

    detail = _extract_detail(tool_name, args, data)
    if tool_name == "propose_transaction":
        draft = _dict_of(data, "draft")
        warnings = draft.get("validation_warnings") if isinstance(draft.get("validation_warnings"), list) else []
        draft_id = draft.get("id", "")
        if draft.get("is_valid") is False or warnings:
            warn_txt = "；".join(str(w) for w in warnings if str(w).strip()) or "白名單校驗未通過"
            return (
                f"[內部動作備忘 · propose_transaction] 草稿 #{draft_id}「{detail}」已建立，但有校驗警告：{warn_txt}。"
                "請直接點出警告項目，請使用者在確認卡調整或告知正確帳戶／幣別。"
            )
        return (
            f"[內部動作備忘 · propose_transaction] 已建立記帳草稿 #{draft_id}「{detail}」。"
            "互動確認卡片已顯示於畫面，請只用一句自然口語請對方點確認或修改即可，不必條列覆誦欄位或手畫文字卡片。"
        )

    item_id = data.get("id") or _dict_of(data, "item").get("id") or _dict_of(data, "habit").get("id")
    id_part = f"（ID #{item_id}）" if item_id else ""
    extra = f"「{detail}」" if detail else ""
    return (
        f"[內部動作備忘 · {tool_name}] {_WRITE_LABELS[tool_name]}{extra}{id_part}。"
        "系統畫面已同步顯示回執給使用者，回覆時請直接用自然口語輕鬆帶過即可，不必條列覆誦所有欄位。"
    )


__all__ = ["ToolReceipt", "build_tool_receipt", "format_tool_result_for_llm"]
