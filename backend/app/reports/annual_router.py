"""FastAPI router for Annual Reviews (/api/v1/reports/annual/*)."""

from typing import Annotated

import aiosqlite
from app.core.database import get_db
from app.reports.annual_coach import save_annual_answers, synthesize_annual_reflections
from app.reports.annual_questions import get_annual_questions_catalog
from app.reports.annual_schemas import (
    AnnualAnswersUpsertRequest,
    AnnualQuestionsCatalogResponse,
    AnnualReviewExportResponse,
    AnnualReviewGenerateRequest,
    AnnualReviewListItem,
    AnnualReviewResponse,
    AnnualSynthesizeRequest,
)
from app.reports.annual_service import (
    export_annual_review_markdown,
    generate_annual_review,
    get_annual_review,
    list_annual_reviews,
)
from fastapi import APIRouter, Depends, HTTPException, Query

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
