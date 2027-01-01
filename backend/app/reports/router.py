"""FastAPI router for monthly summary reports and system-correction reflections."""

from typing import Annotated

import aiosqlite
from app.core.database import get_db
from app.reports.schemas import (
    MonthlyReflectionPayload,
    MonthlyReportGenerateRequest,
    MonthlyReportListItem,
    MonthlyReportResponse,
)
from app.reports.service import (
    generate_monthly_report,
    get_monthly_report,
    list_monthly_reports,
    save_monthly_reflection,
)
from fastapi import APIRouter, Depends, HTTPException, Query

router = APIRouter(prefix="/api/v1/reports", tags=["reports"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.get("/monthly", response_model=list[MonthlyReportListItem])
async def get_all_monthly_reports(db: DbConn) -> list[MonthlyReportListItem]:
    """List historical generated monthly reports."""
    return await list_monthly_reports(db)


@router.get("/monthly/{month}", response_model=MonthlyReportResponse)
async def get_single_monthly_report(month: str, db: DbConn) -> MonthlyReportResponse:
    """Fetch existing monthly report for YYYY-MM."""
    report = await get_monthly_report(db, month)
    if not report:
        raise HTTPException(status_code=404, detail=f"No report found for {month}")
    return report


@router.post("/monthly/generate", response_model=MonthlyReportResponse)
async def post_generate_monthly_report_body(
    payload: MonthlyReportGenerateRequest,
    db: DbConn,
) -> MonthlyReportResponse:
    """Generate or recalculate a monthly report with optional persona selection."""
    return await generate_monthly_report(
        db,
        payload.month,
        push=payload.push,
        persona_id=payload.persona_id,
        bypass_cache=payload.bypass_cache,
    )


@router.post("/monthly/{month}/generate", response_model=MonthlyReportResponse)
async def post_generate_monthly_report(
    month: str,
    db: DbConn,
    push: Annotated[bool, Query(description="Whether to publish push notification")] = False,
    persona_id: Annotated[int | None, Query(ge=1)] = None,
    bypass_cache: Annotated[bool, Query()] = False,
) -> MonthlyReportResponse:
    """Manually generate or recalculate a monthly report (preserving saved reflection)."""
    return await generate_monthly_report(
        db,
        month,
        push=push,
        persona_id=persona_id,
        bypass_cache=bypass_cache,
    )


@router.put("/monthly/{month}/reflection", response_model=MonthlyReportResponse)
async def put_monthly_reflection(
    month: str,
    payload: MonthlyReflectionPayload,
    db: DbConn,
) -> MonthlyReportResponse:
    """Save or update user system-correction reflection notes for a monthly report."""
    return await save_monthly_reflection(db, month, payload)
