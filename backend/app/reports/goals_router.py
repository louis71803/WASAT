"""FastAPI router for Review Goals (/api/v1/reports/goals/*) and reflection anchor preview."""

from datetime import datetime
from typing import Annotated

import aiosqlite
from app.core.database import get_db
from app.goals.anchor import build_goal_reflection_anchor
from app.goals.schemas import (
    GoalBatchTreeCreate,
    GoalNature,
    GoalReflectionAnchorOut,
    GoalStatus,
    LifeDomain,
    ReviewGoalCreate,
    ReviewGoalOut,
    ReviewGoalUpdate,
)
from app.reports.annual_coach import coach_review_goal
from app.reports.annual_schemas import (
    GoalCoachRequest,
    GoalCoachResponse,
    GoalLinkHabitRequest,
    GoalLinkScheduleRequest,
)
from app.reports.goals_service import (
    create_review_goal,
    create_review_goal_tree,
    delete_review_goal,
    link_goal_to_habit,
    link_goal_to_schedule,
    list_review_goals,
    update_review_goal,
)
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

router = APIRouter(prefix="/api/v1/reports", tags=["review-goals"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.get("/goals", response_model=list[ReviewGoalOut])
async def read_review_goals(
    db: DbConn,
    year: Annotated[int | None, Query(ge=2000, le=2100)] = None,
    as_tree: Annotated[bool, Query()] = False,
    include_habit_progress: Annotated[bool, Query()] = False,
    life_domain: Annotated[LifeDomain | None, Query()] = None,
    goal_nature: Annotated[GoalNature | None, Query()] = None,
    goal_status: Annotated[GoalStatus | None, Query(alias="status")] = None,
) -> list[ReviewGoalOut]:
    """List goals (flat or 2-level parent-child tree) with optional live habit progress."""
    return await list_review_goals(
        db,
        target_year=year,
        as_tree=as_tree,
        include_habit_progress=include_habit_progress,
        life_domain=life_domain,
        goal_nature=goal_nature,
        status=goal_status,
    )


@router.get("/goals/reflection-anchor", response_model=GoalReflectionAnchorOut)
async def read_goal_reflection_anchor(
    db: DbConn,
    target_year: Annotated[int | None, Query(ge=2000, le=2100)] = None,
) -> GoalReflectionAnchorOut:
    """Preview the slow-think reflection & companion letter anchor for a target year."""
    year = target_year if target_year is not None else datetime.now().year
    return await build_goal_reflection_anchor(db, year)


@router.post("/goals", response_model=ReviewGoalOut, status_code=status.HTTP_201_CREATED)
async def post_review_goal(payload: ReviewGoalCreate, db: DbConn) -> ReviewGoalOut:
    """Create a top-level goal or child action under a top-level parent."""
    try:
        return await create_review_goal(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/goals/batch-tree", response_model=ReviewGoalOut, status_code=status.HTTP_201_CREATED)
async def post_review_goal_tree(payload: GoalBatchTreeCreate, db: DbConn) -> ReviewGoalOut:
    """Atomically create 1 North Star parent goal and 1..5 child actions."""
    try:
        return await create_review_goal_tree(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/goals/coach", response_model=GoalCoachResponse)
async def post_coach_review_goal(payload: GoalCoachRequest, db: DbConn) -> GoalCoachResponse:
    """Ask persona Goal Coach for 1 North Star parent + 1..3 controllable child actions."""
    return await coach_review_goal(db, payload)


@router.patch("/goals/{goal_id}", response_model=ReviewGoalOut)
async def patch_review_goal(
    goal_id: int,
    payload: ReviewGoalUpdate,
    db: DbConn,
) -> ReviewGoalOut:
    """Update a review goal's parent, 6x3 metadata, progress, status, or reflection."""
    try:
        updated = await update_review_goal(db, goal_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not updated:
        raise HTTPException(status_code=404, detail="Review goal not found")
    return updated


@router.delete("/goals/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_review_goal(
    goal_id: int,
    db: DbConn,
    cascade_children: Annotated[bool, Query()] = False,
) -> Response:
    """Delete a review goal (default unlinks children to top-level; optional cascade)."""
    deleted = await delete_review_goal(db, goal_id, cascade_children=cascade_children)
    if not deleted:
        raise HTTPException(status_code=404, detail="Review goal not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/goals/{goal_id}/link-schedule", response_model=ReviewGoalOut)
async def post_link_goal_to_schedule(
    goal_id: int,
    db: DbConn,
    payload: GoalLinkScheduleRequest | None = None,
) -> ReviewGoalOut:
    """Idempotently schedule a check-in reminder (+ Google Tasks sync)."""
    updated = await link_goal_to_schedule(db, goal_id, payload or GoalLinkScheduleRequest())
    if not updated:
        raise HTTPException(status_code=404, detail="Review goal not found")
    return updated


@router.post("/goals/{goal_id}/link-habit", response_model=ReviewGoalOut)
async def post_link_goal_to_habit(
    goal_id: int,
    db: DbConn,
    payload: GoalLinkHabitRequest | None = None,
) -> ReviewGoalOut:
    """Link an existing habit (existing_habit_id) or create a new tracked habit."""
    try:
        updated = await link_goal_to_habit(db, goal_id, payload or GoalLinkHabitRequest())
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=f"無法轉為習慣（可能已存在同名習慣）：{exc}") from exc
    if not updated:
        raise HTTPException(status_code=404, detail="Review goal not found")
    return updated
