"""FastAPI router for /api/v1/finance endpoints (options, summary, transactions, recent/delete, drafts)."""

from typing import Annotated, Literal

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import JSONResponse

from app.core.database import get_db
from app.core.schemas import ErrorResponse
from app.finance.client import (
    FireflyNotFoundError,
    FireflyUnavailableError,
    FireflyValidationError,
)
from app.finance.drafts import (
    cancel_transaction_draft,
    confirm_transaction_draft,
    create_transaction_draft,
    list_transaction_drafts,
)
from app.finance.schemas import (
    FinanceOptionsResponse,
    FinanceSummaryResponse,
    RecentTransactionItem,
    TransactionCreateRequest,
    TransactionDraftConfirmRequest,
    TransactionDraftCreateRequest,
    TransactionDraftResponse,
    TransactionResponse,
    TransactionUpdateRequest,
)
from app.finance.service import (
    get_finance_options,
    get_finance_summary,
    record_transaction,
)
from app.finance.transactions import (
    delete_finance_transaction,
    list_recent_transactions,
    update_recorded_transaction,
)

router = APIRouter(prefix="/api/v1/finance", tags=["finance"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


def _error_503(message: str, detail: str) -> JSONResponse:
    err = ErrorResponse(code="FIREFLY_UNAVAILABLE", message=message, detail=detail)
    return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=err.model_dump())


def _error_422(message: str, detail: str | None) -> JSONResponse:
    err = ErrorResponse(code="FIREFLY_VALIDATION_ERROR", message=message, detail=detail)
    return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, content=err.model_dump())


def _error_404(message: str) -> JSONResponse:
    err = ErrorResponse(code="FIREFLY_NOT_FOUND", message=message)
    return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content=err.model_dump())


@router.get("/options", response_model=FinanceOptionsResponse, responses={503: {"model": ErrorResponse}})
async def read_finance_options(db: DbConn) -> FinanceOptionsResponse | JSONResponse:
    """Get active asset accounts, enabled currencies, and categories from Firefly III."""
    try:
        return await get_finance_options(db)
    except FireflyUnavailableError as exc:
        return _error_503("Firefly III service is unavailable or not configured.", exc.message)


@router.get("/summary", response_model=FinanceSummaryResponse, responses={503: {"model": ErrorResponse}})
async def read_finance_summary(
    db: DbConn,
    range_type: Annotated[Literal["today", "month"], Query(alias="range")] = "month",
    currency: Annotated[str | None, Query()] = None,
) -> FinanceSummaryResponse | JSONResponse:
    """Get spending summary, budget remaining, and top-4 categories for a specific currency."""
    try:
        return await get_finance_summary(db, range_type=range_type, currency=currency)
    except FireflyUnavailableError as exc:
        return _error_503("Firefly III service is unavailable or not configured.", exc.message)


@router.get(
    "/transactions/recent",
    response_model=list[RecentTransactionItem],
    responses={503: {"model": ErrorResponse}},
)
async def read_recent_transactions(
    db: DbConn,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
) -> list[RecentTransactionItem] | JSONResponse:
    """List recent transactions across withdrawals, deposits, and transfers."""
    try:
        return await list_recent_transactions(db, limit=limit)
    except FireflyUnavailableError as exc:
        return _error_503("Firefly III service is unavailable or not configured.", exc.message)


@router.post(
    "/transactions",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
    responses={422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
async def create_finance_transaction(
    payload: TransactionCreateRequest,
    db: DbConn,
) -> TransactionResponse | JSONResponse:
    """Record a manual transaction (withdrawal/deposit/transfer) in Firefly III."""
    try:
        return await record_transaction(db, payload)
    except FireflyValidationError as exc:
        return _error_422(exc.message, exc.detail)
    except FireflyUnavailableError as exc:
        return _error_503("Failed to record transaction because Firefly III is unavailable.", exc.message)


@router.patch(
    "/transactions/{tx_id}",
    response_model=TransactionResponse,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
async def patch_finance_transaction(
    tx_id: str,
    payload: TransactionUpdateRequest,
    db: DbConn,
) -> TransactionResponse | JSONResponse:
    """Partially update tags, category, title, amount, accounts, date, or notes on a recorded Firefly transaction."""
    try:
        return await update_recorded_transaction(db, tx_id, payload)
    except FireflyNotFoundError as exc:
        return _error_404(exc.message)
    except FireflyValidationError as exc:
        return _error_422(exc.message, exc.detail)
    except FireflyUnavailableError as exc:
        return _error_503("Failed to update transaction because Firefly III is unavailable.", exc.message)


@router.delete(
    "/transactions/{tx_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
async def remove_finance_transaction(tx_id: str, db: DbConn) -> Response:
    """Delete a mistaken transaction from Firefly III."""
    try:
        await delete_finance_transaction(db, tx_id)
    except FireflyValidationError as exc:
        return _error_422(exc.message, exc.detail)
    except FireflyUnavailableError as exc:
        return _error_503("Failed to delete transaction because Firefly III is unavailable.", exc.message)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/drafts", response_model=list[TransactionDraftResponse])
async def get_drafts(
    db: DbConn,
    status_filter: Annotated[str | None, Query(alias="status")] = "pending",
    conversation_id: Annotated[int | None, Query()] = None,
) -> list[TransactionDraftResponse]:
    """List transaction drafts (defaults to pending drafts, optionally scoped to conversation_id)."""
    return await list_transaction_drafts(
        db,
        status_filter=status_filter,
        conversation_id=conversation_id,
    )


@router.post("/drafts", response_model=TransactionDraftResponse, status_code=status.HTTP_201_CREATED)
async def create_draft(payload: TransactionDraftCreateRequest, db: DbConn) -> TransactionDraftResponse:
    """Create a pending HITL transaction draft without writing to Firefly III."""
    return await create_transaction_draft(db, payload)


@router.post(
    "/drafts/{draft_id}/confirm",
    response_model=TransactionDraftResponse,
    responses={422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
async def confirm_draft(
    draft_id: int,
    db: DbConn,
    overrides: TransactionDraftConfirmRequest | None = None,
) -> TransactionDraftResponse | JSONResponse:
    """Confirm a transaction draft (applying optional overrides) and commit to Firefly III."""
    try:
        confirmed = await confirm_transaction_draft(db, draft_id, overrides)
    except FireflyValidationError as exc:
        return _error_422(exc.message, exc.detail)
    except FireflyUnavailableError as exc:
        return _error_503("Failed to confirm draft because Firefly III is unavailable.", exc.message)
    if not confirmed:
        raise HTTPException(status_code=404, detail="Transaction draft not found")
    return confirmed


@router.post("/drafts/{draft_id}/cancel", response_model=TransactionDraftResponse)
async def cancel_draft(draft_id: int, db: DbConn) -> TransactionDraftResponse:
    """Cancel a pending transaction draft."""
    cancelled = await cancel_transaction_draft(db, draft_id)
    if not cancelled:
        raise HTTPException(status_code=404, detail="Transaction draft not found")
    return cancelled
