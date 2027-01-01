"""FastAPI router for Annual Reviews (/api/v1/reports/annual/*) and Review Goals (/api/v1/reports/goals/*)."""

from typing import Annotated

import aiosqlite
from app.core.database import get_db
from app.reports.annual_coach import (
    coach_review_goal,
    save_annual_answers,
    synthesize_annual_reflections,
)
from app.reports.annual_questions import get_annual_questions_catalog
from app.reports.annual_schemas import (
    AnnualAnswersUpsertRequest,
    AnnualQuestionsCatalogResponse,
    AnnualReviewExportResponse,
    AnnualReviewGenerateRequest,
    AnnualReviewListItem,
    AnnualReviewResponse,
    AnnualSynthesizeRequest,
    GoalCoachRequest,
    GoalCoachResponse,
    GoalLinkHabitRequest,
    GoalLinkScheduleRequest,
    ReviewGoalCreate,
    ReviewGoalResponse,
    ReviewGoalUpdate,
)
from app.reports.annual_service import (
    export_annual_review_markdown,
    generate_annual_review,
    get_annual_review,
    list_annual_reviews,
)
from app.reports.goals_service import (
    create_review_goal,
    delete_review_goal,
    link_goal_to_habit,
    link_goal_to_schedule,
    list_review_goals,
    update_review_goal,
)
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

router = APIRouter(prefix="/api/v1/reports", tags=["annual-reviews"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.get("/annual/questions", response_model=AnnualQuestionsCatalogResponse)
async def read_annual_questions_catalog(
    year: Annotated[int | None, Query(ge=2000, le=2100)] = None,
) -> AnnualQuestionsCatalogResponse:
    """Return built-in 6-group / 12-question optional annual reflection catalog."""
    return AnnualQuestionsCatalogResponse(**get_annual_questions_catalog(review_year=year))


@router.get("/annual", response_model=list[AnnualReviewListItem])
async def read_annual_reviews_list(db: DbConn) -> list[AnnualReviewListItem]:
    """List all created annual reviews ordered by year descending."""
    return await list_annual_reviews(db)


@router.get("/annual/{year}", response_model=AnnualReviewResponse)
async def read_single_annual_review(year: int, db: DbConn) -> AnnualReviewResponse:
    """Fetch an existing annual review including answers, clues, and cross-year goals."""
    review = await get_annual_review(db, year)
    if not review:
        raise HTTPException(status_code=404, detail=f"No annual review found for {year}")
    return review


@router.post("/annual/{year}/generate", response_model=AnnualReviewResponse)
async def post_generate_annual_review(
    year: int,
    db: DbConn,
    payload: AnnualReviewGenerateRequest | None = None,
) -> AnnualReviewResponse:
    """Generate or refresh an annual review while preserving handwritten answers & synthesis."""
    req = payload or AnnualReviewGenerateRequest()
    try:
        return await generate_annual_review(
            db,
            year,
            start_date=req.start_date,
            end_date=req.end_date,
            persona_id=req.persona_id,
            bypass_cache=req.bypass_cache,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put("/annual/{year}/answers", response_model=AnnualReviewResponse)
async def put_annual_answers(
    year: int,
    payload: AnnualAnswersUpsertRequest,
    db: DbConn,
) -> AnnualReviewResponse:
    """Upsert handwritten annual reflection answers (single or batch)."""
    return await save_annual_answers(db, year, payload.answers)


@router.post("/annual/{year}/synthesize", response_model=AnnualReviewResponse)
async def post_synthesize_annual_reflections(
    year: int,
    db: DbConn,
    payload: AnnualSynthesizeRequest | None = None,
) -> AnnualReviewResponse:
    """Ask Worker LLM to synthesize recurring clues and adoptable action cards from answers."""
    req = payload or AnnualSynthesizeRequest()
    try:
        return await synthesize_annual_reflections(db, year, persona_id=req.persona_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/annual/{year}/export", response_model=AnnualReviewExportResponse)
async def read_export_annual_review(year: int, db: DbConn) -> AnnualReviewExportResponse:
    """Export complete annual review, answers, and next-year goals as Markdown."""
    try:
        return await export_annual_review_markdown(db, year)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/goals", response_model=list[ReviewGoalResponse])
async def read_review_goals(
    db: DbConn,
    year: Annotated[int | None, Query(ge=2000, le=2100)] = None,
) -> list[ReviewGoalResponse]:
    """List cross-year goals shared between Annual Review and Monthly Review."""
    return await list_review_goals(db, target_year=year)


@router.post("/goals", response_model=ReviewGoalResponse, status_code=status.HTTP_201_CREATED)
async def post_review_goal(payload: ReviewGoalCreate, db: DbConn) -> ReviewGoalResponse:
    """Create a new annual goal, monthly experiment, or keep practice."""
    return await create_review_goal(db, payload)


@router.post("/goals/coach", response_model=GoalCoachResponse)
async def post_coach_review_goal(payload: GoalCoachRequest, db: DbConn) -> GoalCoachResponse:
    """Ask persona Goal Coach to refine a goal and suggest 2-3 controllable lead steps."""
    return await coach_review_goal(db, payload)


@router.patch("/goals/{goal_id}", response_model=ReviewGoalResponse)
async def patch_review_goal(
    goal_id: int,
    payload: ReviewGoalUpdate,
    db: DbConn,
) -> ReviewGoalResponse:
    """Update a review goal's status, miss_reason, reflection note, or metadata."""
    updated = await update_review_goal(db, goal_id, payload)
    if not updated:
        raise HTTPException(status_code=404, detail="Review goal not found")
    return updated


@router.delete("/goals/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_review_goal(goal_id: int, db: DbConn) -> Response:
    """Delete a review goal."""
    deleted = await delete_review_goal(db, goal_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Review goal not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/goals/{goal_id}/link-schedule", response_model=ReviewGoalResponse)
async def post_link_goal_to_schedule(
    goal_id: int,
    db: DbConn,
    payload: GoalLinkScheduleRequest | None = None,
) -> ReviewGoalResponse:
    """One-click schedule check-in date into W.A.S.A.T. reminders (+ Google Tasks sync)."""
    updated = await link_goal_to_schedule(db, goal_id, payload or GoalLinkScheduleRequest())
    if not updated:
        raise HTTPException(status_code=404, detail="Review goal not found")
    return updated


@router.post("/goals/{goal_id}/link-habit", response_model=ReviewGoalResponse)
async def post_link_goal_to_habit(
    goal_id: int,
    db: DbConn,
    payload: GoalLinkHabitRequest | None = None,
) -> ReviewGoalResponse:
    """One-click convert a goal or practice into a tracked W.A.S.A.T. habit."""
    try:
        updated = await link_goal_to_habit(db, goal_id, payload or GoalLinkHabitRequest())
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=f"無法轉為習慣（可能已存在同名習慣）：{exc}") from exc
    if not updated:
        raise HTTPException(status_code=404, detail="Review goal not found")
    return updated
