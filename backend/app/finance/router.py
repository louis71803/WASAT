"""FastAPI router for /api/v1/finance endpoints with graceful 503 degradation."""

from typing import Annotated, Literal

import aiosqlite
from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse

from app.core.database import get_db
from app.core.schemas import ErrorResponse
from app.finance.client import FireflyUnavailableError
from app.finance.schemas import (
    FinanceSummaryResponse,
    TransactionCreateRequest,
    TransactionResponse,
)
from app.finance.service import get_finance_summary, record_transaction

router = APIRouter(prefix="/api/v1/finance", tags=["finance"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.get(
    "/summary",
    response_model=FinanceSummaryResponse,
    responses={503: {"model": ErrorResponse}},
)
async def read_finance_summary(
    db: DbConn,
    range_type: Annotated[Literal["today", "month"], Query(alias="range")] = "month",
) -> FinanceSummaryResponse | JSONResponse:
    """Get spending summary, budget remaining, and top-4 categories."""
    try:
        return await get_finance_summary(db, range_type=range_type)
    except FireflyUnavailableError as exc:
        err = ErrorResponse(
            code="FIREFLY_UNAVAILABLE",
            message="Firefly III service is unavailable or not configured.",
            detail=exc.message,
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=err.model_dump(),
        )


@router.post(
    "/transactions",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
    responses={503: {"model": ErrorResponse}},
)
async def create_finance_transaction(
    payload: TransactionCreateRequest,
    db: DbConn,
) -> TransactionResponse | JSONResponse:
    """Record a new transaction in Firefly III and emit TransactionRecordedEvent."""
    try:
        return await record_transaction(db, payload)
    except FireflyUnavailableError as exc:
        err = ErrorResponse(
            code="FIREFLY_UNAVAILABLE",
            message="Failed to record transaction because Firefly III is unavailable.",
            detail=exc.message,
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=err.model_dump(),
        )
