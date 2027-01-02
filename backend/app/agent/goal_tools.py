"""Agent Review Goal tools with hard Read-Before-Write slow-think anchor guardrail."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import aiosqlite

from app.goals.anchor import build_goal_reflection_anchor
from app.goals.constants import LIFE_DOMAIN_TO_CATEGORY
from app.goals.schemas import ReviewGoalCreate, ReviewGoalUpdate
from app.goals.service import create_goal, get_goal, update_goal

GOAL_TOOL_NAMES: frozenset[str] = frozenset({
    "get_goals_and_reflection_anchor",
    "update_review_goal",
    "create_review_goal",
})


@dataclass(slots=True)
class TurnGoalGuardState:
    """Per-turn state tracking which target_year reflection anchors were read."""

    read_years: set[int] = field(default_factory=set)


async def has_recent_anchor_read(
    db: aiosqlite.Connection,
    conversation_id: int | None,
    target_year: int,
    *,
    window: int = 6,
) -> bool:
    """Allow cross-turn confirmation when the anchor was read in the last N tool messages."""
    if conversation_id is None:
        return False
    rows = await (
        await db.execute(
            """
            SELECT content, tool_calls_json
            FROM messages
            WHERE conversation_id = ? AND role = 'tool'
            ORDER BY id DESC
            LIMIT ?
            """,
            (conversation_id, window),
        )
    ).fetchall()
    for row in rows:
        meta_raw = row["tool_calls_json"]
        if not meta_raw:
            continue
        try:
            meta = json.loads(str(meta_raw))
        except (json.JSONDecodeError, TypeError):
            continue
        if not isinstance(meta, dict) or meta.get("name") != "get_goals_and_reflection_anchor":
            continue
        try:
            body = json.loads(str(row["content"] or "{}"))
        except (json.JSONDecodeError, TypeError):
            continue
        if isinstance(body, dict) and not body.get("error") and body.get("target_year") == target_year:
            return True
    return False


async def _ensure_anchor_read(
    db: aiosqlite.Connection,
    *,
    target_year: int,
    conversation_id: int | None,
    goal_guard: TurnGoalGuardState | None,
) -> dict[str, Any] | None:
    """Return a hard-block error payload if the reflection anchor has not been read yet."""
    if goal_guard is not None and target_year in goal_guard.read_years:
        return None
    if await has_recent_anchor_read(db, conversation_id, target_year):
        if goal_guard is not None:
            goal_guard.read_years.add(target_year)
        return None
    return {
        "ok": False,
        "status": "anchor_read_required",
        "error": (
            f"寫入阻擋：修改或新增 {target_year} 年度目標前，必須先呼叫 "
            f"`get_goals_and_reflection_anchor(target_year={target_year})` "
            "讀取使用者的第二層慢想自省工作坊作答、年度總結信與現行目標樹，確認對齊初衷後才能寫入。"
        ),
        "required_tool": "get_goals_and_reflection_anchor",
        "target_year": target_year,
    }


async def execute_get_goals_and_reflection_anchor(
    db: aiosqlite.Connection,
    *,
    target_year: int | None = None,
    goal_guard: TurnGoalGuardState | None = None,
) -> dict[str, Any]:
    """Read reflection anchor + goal tree and unlock write guard for target_year."""
    year = int(target_year) if target_year is not None else datetime.now().year
    anchor = await build_goal_reflection_anchor(db, year)
    if goal_guard is not None:
        goal_guard.read_years.add(year)
    return {
        "ok": True,
        "anchor_verified": True,
        **anchor.model_dump(),
    }


async def execute_update_review_goal(
    db: aiosqlite.Connection,
    args: dict[str, Any],
    *,
    conversation_id: int | None = None,
    goal_guard: TurnGoalGuardState | None = None,
) -> dict[str, Any]:
    """Update an existing goal after enforcing Read-Before-Write anchor check."""
    if "goal_id" not in args or args["goal_id"] is None:
        return {"ok": False, "error": "缺少 goal_id。"}
    goal_id = int(args["goal_id"])
    existing = await get_goal(db, goal_id)
    if not existing:
        return {"ok": False, "status": "not_found", "error": f"找不到目標 ID #{goal_id}。"}

    blocked = await _ensure_anchor_read(
        db,
        target_year=existing.target_year,
        conversation_id=conversation_id,
        goal_guard=goal_guard,
    )
    if blocked is not None:
        return blocked

    rationale = str(args.get("anchor_rationale") or "").strip()
    if not rationale:
        return {
            "ok": False,
            "error": "請填寫非空的 anchor_rationale，簡述此次調整如何對齊使用者的慢想自省或年度總結信。",
        }

    patch_keys = (
        "title", "parent_goal_id", "life_domain", "goal_nature", "status",
        "progress_current", "progress_target", "check_in_date", "why_note",
        "miss_reason", "reflection_note",
    )
    patch_data = {k: args[k] for k in patch_keys if k in args}
    payload = ReviewGoalUpdate(**patch_data)
    updated = await update_goal(
        db,
        goal_id,
        payload,
        actor="agent",
        reason=rationale,
        anchor_ref=f"reflection_anchor:{existing.target_year}",
    )
    assert updated is not None
    return {"ok": True, "goal": updated.model_dump()}


async def execute_create_review_goal(
    db: aiosqlite.Connection,
    args: dict[str, Any],
    *,
    conversation_id: int | None = None,
    goal_guard: TurnGoalGuardState | None = None,
) -> dict[str, Any]:
    """Create a goal or child action after enforcing Read-Before-Write anchor check."""
    target_year = int(args.get("target_year") or datetime.now().year)
    blocked = await _ensure_anchor_read(
        db,
        target_year=target_year,
        conversation_id=conversation_id,
        goal_guard=goal_guard,
    )
    if blocked is not None:
        return blocked

    rationale = str(args.get("anchor_rationale") or "").strip()
    if not rationale:
        return {
            "ok": False,
            "error": "請填寫非空的 anchor_rationale，簡述此目標如何對齊使用者的慢想自省或年度總結信。",
        }

    life_domain = str(args.get("life_domain") or "self_growth")
    goal_nature = str(args.get("goal_nature") or "milestone")
    default_type = "keep_practice" if goal_nature == "habit" else (
        "monthly_experiment" if goal_nature == "exploration" else "annual_goal"
    )
    payload = ReviewGoalCreate(
        target_year=target_year,
        parent_goal_id=int(args["parent_goal_id"]) if args.get("parent_goal_id") is not None else None,
        title=str(args.get("title") or "").strip(),
        category=LIFE_DOMAIN_TO_CATEGORY.get(life_domain, "life"),
        life_domain=life_domain,  # type: ignore[arg-type]
        goal_type=str(args.get("goal_type") or default_type),  # type: ignore[arg-type]
        goal_nature=goal_nature,  # type: ignore[arg-type]
        why_note=str(args.get("why_note") or ""),
        check_in_date=args.get("check_in_date"),
        progress_target=int(args.get("progress_target") or 1),
    )
    created = await create_goal(
        db,
        payload,
        actor="agent",
        reason=rationale,
        anchor_ref=f"reflection_anchor:{target_year}",
    )
    return {"ok": True, "goal": created.model_dump()}


async def dispatch_goal_tool(
    db: aiosqlite.Connection,
    tool_name: str,
    args: dict[str, Any],
    *,
    conversation_id: int | None = None,
    goal_guard: TurnGoalGuardState | None = None,
) -> dict[str, Any] | None:
    """Dispatch any registered goal tool; returns None if tool_name is not a goal tool."""
    if tool_name == "get_goals_and_reflection_anchor":
        raw_y = args.get("target_year")
        return await execute_get_goals_and_reflection_anchor(
            db,
            target_year=int(raw_y) if raw_y is not None else None,
            goal_guard=goal_guard,
        )
    if tool_name == "update_review_goal":
        return await execute_update_review_goal(
            db, args, conversation_id=conversation_id, goal_guard=goal_guard
        )
    if tool_name == "create_review_goal":
        return await execute_create_review_goal(
            db, args, conversation_id=conversation_id, goal_guard=goal_guard
        )
    return None
