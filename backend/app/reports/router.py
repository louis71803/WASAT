"""FastAPI router for monthly summary reports."""

from typing import Annotated

import aiosqlite
from app.core.database import get_db
from app.reports.schemas import (
    MonthlyReportListItem,
    MonthlyReportResponse,
)
from app.reports.service import (
    generate_monthly_report,
    get_monthly_report,
    list_monthly_reports,
)
from fastapi import APIRouter, Depends, HTTPException, Query

router = APIRouter(prefix="/api/v1/reports", tags=["reports"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.get("/monthly", response_model=list[MonthlyReportListItem])
async def get_all_monthly_reports(
    db: DbConn,
) -> list[MonthlyReportListItem]:
    """List historical generated monthly reports."""
    return await list_monthly_reports(db)


@router.get("/monthly/{month}", response_model=MonthlyReportResponse)
async def get_single_monthly_report(
    month: str,
    db: DbConn,
) -> MonthlyReportResponse:
    """Fetch existing monthly report for YYYY-MM."""
    report = await get_monthly_report(db, month)
    if not report:
        raise HTTPException(status_code=404, detail=f"No report found for {month}")
    return report


@router.post("/monthly/{month}/generate", response_model=MonthlyReportResponse)
async def post_generate_monthly_report(
    month: str,
    db: DbConn,
    push: Annotated[bool, Query(description="Whether to publish push notification")] = False,
) -> MonthlyReportResponse:
    """Manually generate or re-calculate a monthly report."""
    return await generate_monthly_report(db, month, push=push)
