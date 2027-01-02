"""Prompt builder and deterministic offline fallbacks for M15L Weekly Reviews."""

from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Any

from app.reports.weekly_schemas import WeeklyGoalProposal, WeeklyTriageProposal


def build_weekly_review_prompts(
    *,
    week_id: str,
    start_date: str,
    end_date: str,
    persona_md: str,
    stats: dict[str, Any],
    overdue_items: list[dict[str, Any]],
    next_preview: list[dict[str, Any]],
    clues: dict[str, Any],
    reflection_anchor_md: str,
) -> tuple[str, str]:
    """Build single-shot structured JSON prompts for Triage, Goal Proposals, and Weekly Summary."""
    sys_prompt = (
        f"{persona_md}\n\n"
        "## Interactive 5-Minute Weekly Review & Todo Triage\n"
        "所有統計數字已由 Python 精算完畢，**嚴禁自行重算或編造數字與事件**。\n"
        "請輸出**唯一一個合法 JSON 物件**（不要包在額外解說裡），欄位如下：\n"
        "{\n"
        '  "triage_proposals": [\n'
        "    {\n"
        '      "schedule_id": 12,\n'
        '      "suggested_action": "complete | update | postpone | delete | keep",\n'
        '      "suggested_title": "若建議 update（如複合待辦已完成一半），填保留未完事項的新標題，否則 null",\n'
        '      "suggested_description": "選填補充備註或 null",\n'
        '      "suggested_date": "若建議 postpone 填 YYYY-MM-DD，否則 null",\n'
        '      "reason": "簡短一句判斷理由（<= 60 字）"\n'
        "    }\n"
        "  ],\n"
        '  "goal_proposals": [\n'
        "    {\n"
        '      "goal_id": 5,\n'
        '      "goal_title": "目標名稱",\n'
        '      "parent_title": "母目標名稱或 null",\n'
        '      "suggested_action": "keep_on_track | adjust_pace | update_note | mark_done",\n'
        '      "suggested_note": "溫和具體的微調建議（<= 80 字）",\n'
        '      "suggested_progress": null,\n'
        '      "anchor_check": "必填：引用下方慢想自省工作坊或年度總結信中哪一條初衷／能量原則作為依據（<= 100 字）"\n'
        "    }\n"
        "  ],\n"
        '  "companion_summary": "以你的人設口吻寫一段溫暖精簡的本週短評（Markdown，僅用 ### 與條列，<= 260 字，自然肯定本週完成與讀書／習慣心得，絕不說教）"\n'
        "}\n"
        "規則：\n"
        "1. `triage_proposals` 僅針對下方提供的 `overdue_pending_todos` 給建議；若近期訊息／已完成項目暗示某複合待辦已完成一半，優先建議 `update` 拆分保留未完部分而非整筆 `complete`。\n"
        "2. `goal_proposals` 最多 3 筆，每筆都必須填寫非空 `anchor_check` 對照慢想錨點；若本週無需微調可給 `keep_on_track` 或空陣列。\n"
        "3. `companion_summary` 嚴禁使用 `####` 標題與制式客服結尾。"
    )
    payload = {
        "week_id": week_id,
        "period": f"{start_date} ~ {end_date}",
        "completed_schedules": stats.get("completed_schedules", 0),
        "completed_todos": stats.get("completed_todos", 0),
        "pomodoro_sessions": stats.get("pomodoro_sessions", 0),
        "pomodoro_minutes": stats.get("pomodoro_minutes", 0),
        "habit_stats": (stats.get("habit_stats") or [])[:10],
        "habit_entry_highlights": (stats.get("habit_entry_highlights") or [])[:8],
        "overdue_pending_todos": overdue_items[:15],
        "next_week_preview": next_preview[:10],
        "recent_clues": clues,
    }
    user_parts = [
        "## 本週精算數據與過期待辦清單\n```json\n"
        + json.dumps(payload, ensure_ascii=False, indent=2)[:7000]
        + "\n```",
        "## 年度慢想自省與目標樹錨點（調整目標必先對照）\n" + reflection_anchor_md[:2600],
    ]
    return sys_prompt, "\n\n".join(user_parts)


def build_fallback_triage_proposals(
    overdue_items: list[dict[str, Any]],
    today_local: date,
) -> list[WeeklyTriageProposal]:
    """Deterministic triage baseline when Worker LLM is offline or before AI refresh."""
    default_next_week = (today_local + timedelta(days=7)).isoformat()
    proposals: list[WeeklyTriageProposal] = []
    for item in overdue_items:
        days = int(item.get("overdue_days") or 0)
        if days >= 14:
            action = "delete"
            reason = f"已停滯 {days} 天，建議確認是否已過時可刪除或重新排期。"
            s_date = None
        else:
            action = "postpone"
            reason = f"已逾期／停滯 {days} 天，可順延至下週或確認已完成。"
            s_date = default_next_week
        proposals.append(
            WeeklyTriageProposal(
                schedule_id=int(item["schedule_id"]),
                title=str(item["title"]),
                description=str(item.get("description") or ""),
                kind=str(item.get("kind") or "todo"),
                due_or_created=str(item.get("due_or_created") or ""),
                overdue_days=days,
                suggested_action=action,  # type: ignore[arg-type]
                suggested_date=s_date,
                reason=reason,
            )
        )
    return proposals


def build_fallback_goal_proposals(
    active_goals_tree: list[dict[str, Any]],
    has_reflection_anchor: bool,
) -> list[WeeklyGoalProposal]:
    """Deterministic gentle weekly goal check-in proposals."""
    anchor_text = (
        "對照年度慢想自省與總結信：以穩健節奏推進，避免過度堆疊造成能量透支。"
        if has_reflection_anchor
        else "尚未填寫年度慢想自省，先以本週實際能量節奏溫和推進即可。"
    )
    proposals: list[WeeklyGoalProposal] = []
    for root in active_goals_tree[:2]:
        if str(root.get("status")) != "active":
            continue
        children = root.get("children") or []
        target = next((c for c in children if str(c.get("status")) == "active"), None)
        if target is not None:
            proposals.append(
                WeeklyGoalProposal(
                    goal_id=int(target["id"]),
                    goal_title=str(target["title"]),
                    parent_title=str(root["title"]),
                    suggested_action="keep_on_track",
                    suggested_note="持續保持本週節奏，下週安排一個具體時段推進一步。",
                    anchor_check=anchor_text,
                )
            )
        else:
            proposals.append(
                WeeklyGoalProposal(
                    goal_id=int(root["id"]),
                    goal_title=str(root["title"]),
                    suggested_action="keep_on_track",
                    suggested_note="確認本週投入方向是否仍符合初衷，必要時微調節奏。",
                    anchor_check=anchor_text,
                )
            )
    return proposals


def build_fallback_companion_summary(
    week_id: str,
    start_date: str,
    end_date: str,
    stats: dict[str, Any],
    overdue_count: int,
    next_count: int,
) -> str:
    """Deterministic warm weekly summary when Worker LLM is offline."""
    done_total = int(stats.get("completed_schedules", 0)) + int(stats.get("completed_todos", 0))
    pomo_min = int(stats.get("pomodoro_minutes", 0))
    pomo_cnt = int(stats.get("pomodoro_sessions", 0))
    entries_cnt = len(stats.get("habit_entry_highlights") or [])
    lines = [
        f"### ✨ {week_id} 本週生活回顧（{start_date} ～ {end_date}）",
        f"- 本週完成 **{done_total}** 項行程與待辦，累計專注 **{pomo_min} 分鐘**（{pomo_cnt} 顆番茄鐘）。",
    ]
    if entries_cnt > 0:
        lines.append(f"- 習慣筆記庫留下 **{entries_cnt}** 筆成長紀錄，每一步都有跡可循。")
    if overdue_count > 0:
        lines.append(f"- 目前有 **{overdue_count}** 項過期／停滯待辦待拍板，順手清理後下週會清爽很多。")
    if next_count > 0:
        lines.append(f"- 下週已排定 **{next_count}** 項重點行程，記得留點呼吸與緩衝空檔。")
    return "\n".join(lines)
