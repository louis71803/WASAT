"""Row serialization, audit log helpers, and 2-level tree nesting for Review Goals."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import aiosqlite

from app.goals.constants import (
    GOAL_NATURES,
    LIFE_DOMAINS,
    infer_goal_nature,
    infer_life_domain,
)
from app.goals.schemas import GoalAdjustmentEntry, ReviewGoalOut

_MAX_ADJUSTMENT_LOG = 20


def parse_adjustment_log(raw: str | None) -> list[GoalAdjustmentEntry]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if not isinstance(parsed, list):
        return []
    out: list[GoalAdjustmentEntry] = []
    for item in parsed[-_MAX_ADJUSTMENT_LOG:]:
        if isinstance(item, dict) and item.get("at"):
            actor = str(item.get("actor") or "user")
            if actor not in ("user", "agent", "system", "weekly_review"):
                actor = "user"
            out.append(
                GoalAdjustmentEntry(
                    at=str(item["at"]),
                    actor=actor,  # type: ignore[arg-type]
                    action=str(item.get("action") or "update"),
                    reason=str(item.get("reason") or ""),
                    anchor_ref=str(item.get("anchor_ref") or ""),
                )
            )
    return out


def append_adjustment_log(
    existing_raw: str | None,
    *,
    actor: str,
    action: str,
    reason: str,
    anchor_ref: str = "",
) -> str:
    """Append an audit log entry and cap history to the latest 20 entries."""
    entries = parse_adjustment_log(existing_raw)
    safe_actor = actor if actor in ("user", "agent", "system", "weekly_review") else "user"
    entries.append(
        GoalAdjustmentEntry(
            at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            actor=safe_actor,  # type: ignore[arg-type]
            action=action[:40],
            reason=reason.strip()[:400],
            anchor_ref=anchor_ref.strip()[:120],
        )
    )
    return json.dumps([e.model_dump() for e in entries[-_MAX_ADJUSTMENT_LOG:]], ensure_ascii=False)


def row_to_goal(row: aiosqlite.Row) -> ReviewGoalOut:
    """Convert a SQLite review_goals row into ReviewGoalOut."""
    keys = row.keys()
    raw_cat = str(row["category"] or "life")
    raw_dom = str(row["life_domain"] or "") if "life_domain" in keys else ""
    life_domain = raw_dom if raw_dom in LIFE_DOMAINS else infer_life_domain(raw_cat)
    raw_nat = str(row["goal_nature"] or "") if "goal_nature" in keys else ""
    linked_hid = int(row["linked_habit_id"]) if row["linked_habit_id"] is not None else None
    gtype = str(row["goal_type"] or "annual_goal")
    goal_nature = raw_nat if raw_nat in GOAL_NATURES else infer_goal_nature(gtype, linked_hid)
    parent_id = (
        int(row["parent_goal_id"])
        if ("parent_goal_id" in keys and row["parent_goal_id"] is not None)
        else None
    )
    p_cur = int(row["progress_current"]) if ("progress_current" in keys and row["progress_current"] is not None) else 0
    p_tgt = int(row["progress_target"]) if ("progress_target" in keys and row["progress_target"] is not None) else 1
    adj_raw = str(row["adjustment_log_json"]) if ("adjustment_log_json" in keys and row["adjustment_log_json"]) else "[]"
    return ReviewGoalOut(
        id=int(row["id"]),
        target_year=int(row["target_year"]),
        parent_goal_id=parent_id,
        title=str(row["title"]),
        category=raw_cat,
        life_domain=life_domain,  # type: ignore[arg-type]
        goal_type=gtype,  # type: ignore[arg-type]
        goal_nature=goal_nature,  # type: ignore[arg-type]
        why_note=str(row["why_note"] or ""),
        check_in_date=str(row["check_in_date"]) if row["check_in_date"] else None,
        status=str(row["status"] or "active"),  # type: ignore[arg-type]
        miss_reason=str(row["miss_reason"]) if row["miss_reason"] else None,  # type: ignore[arg-type]
        reflection_note=str(row["reflection_note"] or ""),
        progress_current=max(0, p_cur),
        progress_target=max(1, p_tgt),
        adjustment_log=parse_adjustment_log(adj_raw),
        linked_schedule_id=int(row["linked_schedule_id"]) if row["linked_schedule_id"] is not None else None,
        linked_habit_id=linked_hid,
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


def nest_goals_tree(flat_goals: list[ReviewGoalOut]) -> list[ReviewGoalOut]:
    """Assemble flat ReviewGoalOut items into a 2-level parent-child tree."""
    by_id: dict[int, ReviewGoalOut] = {g.id: g.model_copy(update={"children": []}) for g in flat_goals}
    roots: list[ReviewGoalOut] = []
    for g in flat_goals:
        node = by_id[g.id]
        if node.parent_goal_id is not None and node.parent_goal_id in by_id:
            by_id[node.parent_goal_id].children.append(node)
        else:
            roots.append(node)
    return roots
