"""Mutation actions & AI JSON parsing for M15L Weekly Review Triage, Goals & Reflections."""

from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Any

import aiosqlite
from app.goals.schemas import ReviewGoalUpdate
from app.goals.service import get_goal, update_goal
from app.reports.weekly_aggregator import get_user_timezone_name, resolve_week_bounds
from app.reports.weekly_schemas import (
    WeeklyGoalApplyRequest,
    WeeklyGoalProposal,
    WeeklyReflectionUpdateRequest,
    WeeklyReviewOut,
    WeeklyTriageActionItem,
    WeeklyTriageApplyResponse,
    WeeklyTriageProposal,
)
from app.scheduler.schemas import ScheduleItemCreate, ScheduleItemUpdate
from app.scheduler.service import (
    create_schedule_item,
    delete_schedule_item,
    update_schedule_item,
)

_VALID_TRIAGE_ACTIONS = {"complete", "update", "postpone", "delete", "keep"}
_VALID_GOAL_ACTIONS = {"keep_on_track", "adjust_pace", "update_note", "mark_done"}


def parse_ai_triage_proposals(
    raw_items: Any,
    overdue_items: list[dict[str, Any]],
) -> list[WeeklyTriageProposal]:
    """Validate LLM-proposed triage actions against live overdue schedule IDs."""
    if not isinstance(raw_items, list):
        return []
    overdue_map = {int(o["schedule_id"]): o for o in overdue_items}
    out: list[WeeklyTriageProposal] = []
    for item in raw_items[:15]:
        if not isinstance(item, dict):
            continue
        try:
            sid = int(item.get("schedule_id", 0))
        except (TypeError, ValueError):
            continue
        if sid not in overdue_map:
            continue
        base = overdue_map[sid]
        act = str(item.get("suggested_action") or "keep")
        out.append(
            WeeklyTriageProposal(
                schedule_id=sid,
                title=str(base["title"]),
                description=str(base.get("description") or ""),
                kind=str(base.get("kind") or "todo"),
                due_or_created=str(base.get("due_or_created") or ""),
                overdue_days=int(base["overdue_days"]),
                suggested_action=act if act in _VALID_TRIAGE_ACTIONS else "keep",  # type: ignore[arg-type]
                suggested_title=str(item["suggested_title"]).strip()[:160] if item.get("suggested_title") else None,
                suggested_description=str(item["suggested_description"]).strip()[:500] if item.get("suggested_description") else None,
                suggested_date=str(item["suggested_date"]).strip()[:10] if item.get("suggested_date") else None,
                reason=str(item.get("reason") or "").strip()[:120],
            )
        )
    return out


def parse_ai_goal_proposals(raw_items: Any) -> list[WeeklyGoalProposal]:
    """Validate LLM-proposed weekly goal check-ins with mandatory non-empty anchor_check."""
    if not isinstance(raw_items, list):
        return []
    out: list[WeeklyGoalProposal] = []
    for g in raw_items[:3]:
        if not isinstance(g, dict) or not g.get("goal_id"):
            continue
        g_act = str(g.get("suggested_action") or "keep_on_track")
        out.append(
            WeeklyGoalProposal(
                goal_id=int(g["goal_id"]),
                goal_title=str(g.get("goal_title") or "").strip()[:160],
                parent_title=str(g["parent_title"]).strip()[:160] if g.get("parent_title") else None,
                suggested_action=g_act if g_act in _VALID_GOAL_ACTIONS else "keep_on_track",  # type: ignore[arg-type]
                suggested_note=str(g["suggested_note"]).strip()[:240] if g.get("suggested_note") else None,
                suggested_progress=int(g["suggested_progress"]) if isinstance(g.get("suggested_progress"), int) else None,
                anchor_check=str(g.get("anchor_check") or "對照年度慢想自省與總結信。").strip()[:300],
            )
        )
    return out


async def apply_triage_actions(
    db: aiosqlite.Connection,
    week_id: str,
    actions: list[WeeklyTriageActionItem],
    *,
    loader: Any,
) -> WeeklyTriageApplyResponse:
    """Batch-apply triage actions via scheduler/service.py(..., emit_event=True) for full sync."""
    review: WeeklyReviewOut = await loader(db, week_id)
    tz_name = await get_user_timezone_name(db)
    _, _, _, today_local = resolve_week_bounds(review.week_id, tz_name)
    default_postpone = (today_local + timedelta(days=7)).isoformat()

    applied_map: dict[int, str] = {}
    failed_ids: list[int] = []
    for item in actions:
        if item.action == "keep":
            applied_map[item.schedule_id] = "keep"
            continue
        if item.action == "complete":
            res = await update_schedule_item(db, item.schedule_id, ScheduleItemUpdate(status="done"), emit_event=True)
            if res is None:
                failed_ids.append(item.schedule_id)
            else:
                applied_map[item.schedule_id] = "complete"
        elif item.action == "update":
            patch = ScheduleItemUpdate(title=item.title, description=item.description)
            res = await update_schedule_item(db, item.schedule_id, patch, emit_event=True)
            if res is None:
                failed_ids.append(item.schedule_id)
            else:
                applied_map[item.schedule_id] = "update"
        elif item.action == "postpone":
            target_day = item.postpone_date or default_postpone
            ts = f"{target_day}T09:00:00"
            patch = ScheduleItemUpdate(start_at=ts, remind_at=ts, status="pending")
            res = await update_schedule_item(db, item.schedule_id, patch, emit_event=True)
            if res is None:
                failed_ids.append(item.schedule_id)
            else:
                applied_map[item.schedule_id] = "postpone"
        elif item.action == "delete":
            ok = await delete_schedule_item(db, item.schedule_id, emit_event=True)
            if not ok:
                failed_ids.append(item.schedule_id)
            else:
                applied_map[item.schedule_id] = "delete"

    updated_triage = [
        p.model_copy(update={"applied_action": applied_map[p.schedule_id]})  # type: ignore[arg-type]
        if p.schedule_id in applied_map
        else p
        for p in review.triage_proposals
    ]
    await db.execute(
        "UPDATE weekly_reviews SET triage_json = ?, updated_at = datetime('now') WHERE week_id = ?",
        (json.dumps([p.model_dump() for p in updated_triage], ensure_ascii=False), review.week_id),
    )
    await db.commit()
    refreshed: WeeklyReviewOut = await loader(db, review.week_id)
    return WeeklyTriageApplyResponse(
        applied_count=len(applied_map), failed_ids=failed_ids, review=refreshed
    )


async def apply_goal_proposal(
    db: aiosqlite.Connection,
    week_id: str,
    payload: WeeklyGoalApplyRequest,
    *,
    loader: Any,
) -> WeeklyReviewOut:
    """Approve (with audit trail in adjustment_log_json) or dismiss a weekly goal proposal."""
    review: WeeklyReviewOut = await loader(db, week_id)
    if payload.proposal_index >= len(review.goal_proposals):
        raise IndexError("找不到對應的目標提案索引。")
    prop = review.goal_proposals[payload.proposal_index]

    if payload.decision == "approved":
        goal = await get_goal(db, prop.goal_id)
        if goal is None:
            raise KeyError(f"目標 #{prop.goal_id} 不存在。")
        note = (payload.custom_note if payload.custom_note is not None else prop.suggested_note) or ""
        prog = payload.custom_progress if payload.custom_progress is not None else prop.suggested_progress
        patch_kwargs: dict[str, Any] = {}
        if note.strip():
            patch_kwargs["reflection_note"] = note.strip()
        if prog is not None:
            patch_kwargs["progress_current"] = prog
        if prop.suggested_action == "mark_done":
            patch_kwargs["status"] = "completed"
            patch_kwargs["progress_current"] = goal.progress_target
        elif prop.suggested_action == "adjust_pace":
            patch_kwargs["status"] = "adjusted"
        await update_goal(
            db,
            prop.goal_id,
            ReviewGoalUpdate(**patch_kwargs),
            actor="weekly_review",
            reason=note.strip() or f"週回顧 {review.week_id} 核准微調",
            anchor_ref=prop.anchor_check or f"weekly_review:{review.week_id}",
        )

    updated_props = [
        p.model_copy(update={"status": payload.decision}) if idx == payload.proposal_index else p
        for idx, p in enumerate(review.goal_proposals)
    ]
    await db.execute(
        "UPDATE weekly_reviews SET goal_proposals_json = ?, updated_at = datetime('now') WHERE week_id = ?",
        (json.dumps([p.model_dump() for p in updated_props], ensure_ascii=False), review.week_id),
    )
    await db.commit()
    return await loader(db, review.week_id)


async def update_weekly_reflection(
    db: aiosqlite.Connection,
    week_id: str,
    payload: WeeklyReflectionUpdateRequest,
    *,
    loader: Any,
) -> WeeklyReviewOut:
    """Save user's weekly reflection and optionally create a next-week todo (with Google sync)."""
    review: WeeklyReviewOut = await loader(db, week_id)
    text = payload.user_reflection.strip()
    await db.execute(
        "UPDATE weekly_reviews SET user_reflection = ?, updated_at = datetime('now') WHERE week_id = ?",
        (text, review.week_id),
    )
    await db.commit()

    if payload.create_next_week_todo:
        title = (payload.todo_title or text).strip()[:120]
        if title:
            next_monday = (date.fromisoformat(review.end_date) + timedelta(days=1)).isoformat()
            await create_schedule_item(
                db,
                ScheduleItemCreate(
                    kind="todo",
                    title=title,
                    description=f"來自 {review.week_id} 週回顧的下週重點推進",
                    category="general",
                    start_at=f"{next_monday}T09:00:00",
                    remind_at=f"{next_monday}T09:00:00",
                ),
                emit_event=True,
            )
    return await loader(db, review.week_id)
