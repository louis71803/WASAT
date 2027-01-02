"""FastAPI router for M15L Interactive 5-Minute Weekly Review (/api/v1/reports/weekly/*)."""

from typing import Annotated

import aiosqlite
from app.core.database import get_db
from app.reports.weekly_schemas import (
    WeeklyGenerateRequest,
    WeeklyGoalApplyRequest,
    WeeklyReflectionUpdateRequest,
    WeeklyReviewListItem,
    WeeklyReviewOut,
    WeeklyTriageApplyRequest,
    WeeklyTriageApplyResponse,
)
from app.reports.weekly_service import (
    apply_goal_proposal,
    apply_triage_actions,
    generate_weekly_review,
    get_or_init_weekly_review,
    list_weekly_reviews,
    update_weekly_reflection,
)
from fastapi import APIRouter, Depends, HTTPException, Query

router = APIRouter(prefix="/api/v1/reports/weekly", tags=["weekly-reviews"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.get("/list", response_model=list[WeeklyReviewListItem])
async def read_weekly_reviews_list(
    db: DbConn,
    limit: Annotated[int, Query(ge=1, le=52)] = 16,
) -> list[WeeklyReviewListItem]:
    """List recent saved weekly reviews ordered by week_id descending."""
    return await list_weekly_reviews(db, limit=limit)


@router.get("/current", response_model=WeeklyReviewOut)
async def read_current_weekly_review(db: DbConn) -> WeeklyReviewOut:
    """Get or initialize the current ISO week's review (0-LLM fast path)."""
    return await get_or_init_weekly_review(db, None)


@router.get("/{week_id}", response_model=WeeklyReviewOut)
async def read_single_weekly_review(week_id: str, db: DbConn) -> WeeklyReviewOut:
    """Get or initialize a specific ISO week's review (e.g. 2027-W01)."""
    try:
        return await get_or_init_weekly_review(db, week_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{week_id}/generate", response_model=WeeklyReviewOut)
async def post_generate_weekly_review(
    week_id: str,
    db: DbConn,
    payload: WeeklyGenerateRequest | None = None,
) -> WeeklyReviewOut:
    """Generate or refresh AI triage, goal proposals, and weekly summary while preserving user_reflection."""
    req = payload or WeeklyGenerateRequest()
    try:
        return await generate_weekly_review(db, week_id, persona_id=req.persona_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch("/{week_id}/reflection", response_model=WeeklyReviewOut)
async def patch_weekly_reflection(
    week_id: str,
    payload: WeeklyReflectionUpdateRequest,
    db: DbConn,
) -> WeeklyReviewOut:
    """Save user's weekly reflection and optionally add it as a next-week todo."""
    try:
        return await update_weekly_reflection(db, week_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{week_id}/triage/apply", response_model=WeeklyTriageApplyResponse)
async def post_apply_weekly_triage(
    week_id: str,
    payload: WeeklyTriageApplyRequest,
    db: DbConn,
) -> WeeklyTriageApplyResponse:
    """Batch-apply todo triage actions (complete/update/postpone/delete) with full Google & notification sync."""
    try:
        return await apply_triage_actions(db, week_id, payload.actions)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{week_id}/goals/apply", response_model=WeeklyReviewOut)
async def post_apply_weekly_goal_proposal(
    week_id: str,
    payload: WeeklyGoalApplyRequest,
    db: DbConn,
) -> WeeklyReviewOut:
    """Approve (logging anchor_check into adjustment_log_json) or dismiss a weekly goal proposal."""
    try:
        return await apply_goal_proposal(db, week_id, payload)
    except (IndexError, KeyError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
