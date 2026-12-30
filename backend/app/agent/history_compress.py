"""Historical tool-message compression and elapsed conversation gap description."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.agent.context_blocks import FALLBACK_TZ_OFFSETS

MAX_COMPRESSED_TOOL_CHARS = 120
_LIST_COUNT_LABELS: dict[str, tuple[str, str, str]] = {
    "list_schedules": ("items", "已查詢行程清單", "筆"),
    "list_recent_transactions": ("transactions", "已查詢近期交易", "筆"),
    "list_habits": ("habits", "已查詢習慣清單", "項"),
    "list_attachments": ("attachments", "已查詢附件清單", "筆"),
    "search_memory": ("hits", "已檢索紀錄", "筆"),
    "search_diary": ("entries", "已檢索紀錄", "筆"),
}


def _clip_one_line(text: str, limit: int = MAX_COMPRESSED_TOOL_CHARS) -> str:
    clean = " ".join(text.split())
    return clean if len(clean) <= limit else clean[: max(1, limit - 1)].rstrip() + "…"


def _fmt_num(val: Any) -> str:
    try:
        num = float(val)
    except (TypeError, ValueError):
        return str(val or "").strip()
    return str(int(num)) if num.is_integer() else f"{num:g}"


def _summarize_old_tool_content(tool_name: str, content: str) -> str:
    """Condense an older historical role='tool' payload into a single <=120-char memo line."""
    prefix = f"[早期工具備忘 · {tool_name or 'tool'}]"
    if content.strip().startswith("[早期工具備忘"):
        return _clip_one_line(content)
    try:
        data = json.loads(content)
    except (json.JSONDecodeError, TypeError):
        return _clip_one_line(f"{prefix} {content}")
    if not isinstance(data, dict):
        return _clip_one_line(f"{prefix} {content}")
    if data.get("error"):
        return _clip_one_line(f"{prefix} 失敗：{data['error']}")

    if tool_name in ("propose_transaction", "confirm_transaction"):
        draft = data.get("draft") if isinstance(data.get("draft"), dict) else {}
        title = str(draft.get("title") or "記帳項目").strip()
        amt, cur = _fmt_num(draft.get("amount", "")), str(draft.get("currency") or "").strip()
        tag = f"草稿：{title} {amt} {cur}（已處理）" if tool_name == "propose_transaction" else f"已入帳：{title} {amt} {cur}"
        return _clip_one_line(f"{prefix} {tag}")
    if tool_name in _LIST_COUNT_LABELS:
        key, label, unit = _LIST_COUNT_LABELS[tool_name]
        items = data.get(key)
        cnt = len(items) if isinstance(items, list) else int(data.get("count", 0) or 0)
        return _clip_one_line(f"{prefix} {label}（共 {cnt} {unit}）")
    if tool_name == "query_finance":
        return _clip_one_line(f"{prefix} 已查詢財務摘要（{data.get('range_type', 'month')} {data.get('currency', '')}）")
    if tool_name == "log_habit":
        log = data.get("log") if isinstance(data.get("log"), dict) else {}
        return _clip_one_line(f"{prefix} 已打卡：{str(log.get('habit_name') or '習慣').strip()}")

    status = str(data.get("status") or ("ok" if data.get("ok") is True else "")).strip()
    title = str(
        data.get("title")
        or (data.get("item") if isinstance(data.get("item"), dict) else {}).get("title")
        or (data.get("deleted_item") if isinstance(data.get("deleted_item"), dict) else {}).get("title")
        or data.get("message")
        or ""
    ).strip()
    return _clip_one_line(f"{prefix} {' · '.join(p for p in (status, title) if p) or '已完成'}")


def compress_historical_tool_messages(
    messages: list[dict[str, Any]],
    keep_recent_tool_turns: int = 2,
) -> list[dict[str, Any]]:
    """Compress older role='tool' JSON bodies while keeping node pairing and recent turns intact."""
    tool_groups: list[list[int]] = []
    idx, total = 0, len(messages)
    while idx < total:
        if messages[idx].get("role") == "tool":
            group: list[int] = []
            while idx < total and messages[idx].get("role") == "tool":
                group.append(idx)
                idx += 1
            tool_groups.append(group)
        else:
            idx += 1

    keep_count = max(0, keep_recent_tool_turns)
    groups_to_compress = tool_groups[:-keep_count] if keep_count > 0 else tool_groups
    compress_indices = {i for grp in groups_to_compress for i in grp}
    if not compress_indices:
        return list(messages)
    return [
        {**msg, "content": _summarize_old_tool_content(str(msg.get("name") or "tool"), str(msg.get("content") or ""))}
        if i in compress_indices
        else msg
        for i, msg in enumerate(messages)
    ]


def _to_local_dt(utc_dt: datetime, tz_name: str) -> datetime:
    clean_tz = tz_name.strip() or "Asia/Taipei"
    base_utc = utc_dt if utc_dt.tzinfo is not None else utc_dt.replace(tzinfo=UTC)
    try:
        return base_utc.astimezone(ZoneInfo(clean_tz))
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        return base_utc.astimezone(timezone(timedelta(hours=FALLBACK_TZ_OFFSETS.get(clean_tz, 8))))


def _daypart_bucket(local_dt: datetime) -> str:
    h = local_dt.hour
    return "morning" if 5 <= h < 12 else "afternoon" if 12 <= h < 18 else "evening" if 18 <= h < 23 else "late_night"


def describe_elapsed_gap(last_message_created_at_utc: str | None, now_utc: datetime, tz_name: str) -> str:
    """Return a concise Traditional Chinese pacing hint based on gap since previous turn."""
    if not last_message_created_at_utc or not str(last_message_created_at_utc).strip():
        return "今日首次開口（無上輪時間差，可自然開聊或簡短承接前情）"
    try:
        last_utc = datetime.fromisoformat(str(last_message_created_at_utc).strip())
    except ValueError:
        return "今日首次開口（無上輪時間差，可自然開聊或簡短承接前情）"

    last_utc = last_utc if last_utc.tzinfo is not None else last_utc.replace(tzinfo=UTC)
    cur_utc = now_utc if now_utc.tzinfo is not None else now_utc.replace(tzinfo=UTC)
    delta_sec = max(0.0, (cur_utc - last_utc).total_seconds())

    if delta_sec < 180:
        span = f"{int(delta_sec)} 秒" if delta_sec < 60 else f"{max(1, round(delta_sec / 60))} 分鐘"
        return f"距上一則僅約 {span}（連續熱聊中，直接自然接話，切勿重新打招呼）"
    if delta_sec < 45 * 60:
        return f"距上一則約 {max(3, round(delta_sec / 60))} 分鐘（同場對話延續，無需重新寒暄）"

    hours = delta_sec / 3600.0
    last_local, now_local = _to_local_dt(last_utc, tz_name), _to_local_dt(cur_utc, tz_name)
    crossed_major = hours >= 3.0 and (
        last_local.date() != now_local.date() or _daypart_bucket(last_local) != _daypart_bucket(now_local)
    )
    if hours >= 4.0 or crossed_major:
        return (
            f"距上一則已隔約 {hours:.0f} 小時"
            "（跨時段回來了，可自然銜接新話題，不必生硬重提太早之前的瑣事）"
        )
    return f"距上一則已過約 {hours:.1f} 小時（中間休息了一陣子，可自然切回或帶點關心）"


__all__ = ["MAX_COMPRESSED_TOOL_CHARS", "compress_historical_tool_messages", "describe_elapsed_gap"]
