"""FastAPI router for multi-account investments, snapshots, and FX rate management."""

from typing import Annotated, Literal

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import JSONResponse

from app.core.database import get_db
from app.core.schemas import ErrorResponse
from app.finance.client import FireflyUnavailableError
from app.finance.fx_rates import (
    build_fx_rates_response,
    get_fx_rates,
    update_manual_fx_rates,
)
from app.finance.investments import (
    create_investment_account,
    delete_asset_snapshot,
    delete_investment_account,
    list_asset_snapshots,
    list_firefly_accounts_for_linking,
    list_investment_accounts,
    update_investment_account,
    upsert_asset_snapshot,
)
from app.finance.report_schemas import (
    AssetSnapshotResponse,
    AssetSnapshotUpsert,
    FireflyAccountPreview,
    FxManualRatesUpdate,
    FxRatesResponse,
    InvestmentAccountCreate,
    InvestmentAccountResponse,
    InvestmentAccountUpdate,
)

router = APIRouter(prefix="/api/v1/finance", tags=["finance-investments"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


def _error_503(message: str, detail: str) -> JSONResponse:
    err = ErrorResponse(code="FIREFLY_UNAVAILABLE", message=message, detail=detail)
    return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=err.model_dump())


@router.get("/fx-rates", response_model=FxRatesResponse)
async def read_fx_rates(
    db: DbConn,
    refresh: Annotated[bool, Query(description="Force refresh from open.er-api.com")] = False,
) -> FxRatesResponse:
    """Return cached/overridden exchange rates relative to user's base currency."""
    snap = await get_fx_rates(db, force_refresh=refresh)
    return build_fx_rates_response(snap)


@router.put("/fx-rates", response_model=FxRatesResponse)
async def put_manual_fx_rates(
    payload: FxManualRatesUpdate,
    db: DbConn,
) -> FxRatesResponse:
    """Save manual fixed reference exchange rates (1 FOREIGN = X BASE)."""
    try:
        return await update_manual_fx_rates(db, payload.manual_overrides)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get(
    "/investments/firefly-accounts",
    response_model=list[FireflyAccountPreview],
    responses={503: {"model": ErrorResponse}},
)
async def read_firefly_accounts_for_linking(
    db: DbConn,
    month: Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}$")] = None,
    account_type: Annotated[Literal["asset", "expense"], Query()] = "asset",
) -> list[FireflyAccountPreview] | JSONResponse:
    """Preview Firefly asset/expense accounts and month-end balances for binding."""
    try:
        return await list_firefly_accounts_for_linking(db, month_str=month, account_type=account_type)
    except FireflyUnavailableError as exc:
        return _error_503("Firefly III service is unavailable or not configured.", exc.message)


@router.get("/investments/accounts", response_model=list[InvestmentAccountResponse])
async def get_investment_accounts(
    db: DbConn,
    include_inactive: Annotated[bool, Query()] = False,
) -> list[InvestmentAccountResponse]:
    """List registered external investment accounts."""
    return await list_investment_accounts(db, include_inactive=include_inactive)


@router.post(
    "/investments/accounts",
    response_model=InvestmentAccountResponse,
    status_code=status.HTTP_201_CREATED,
)
async def post_investment_account(
    payload: InvestmentAccountCreate,
    db: DbConn,
) -> InvestmentAccountResponse:
    """Register a new external investment account (optionally linked to Firefly III)."""
    try:
        return await create_investment_account(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch("/investments/accounts/{account_id}", response_model=InvestmentAccountResponse)
async def patch_investment_account(
    account_id: int,
    payload: InvestmentAccountUpdate,
    db: DbConn,
) -> InvestmentAccountResponse:
    """Update an existing investment account configuration."""
    try:
        updated = await update_investment_account(db, account_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not updated:
        raise HTTPException(status_code=404, detail="Investment account not found")
    return updated


@router.delete("/investments/accounts/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_investment_account(account_id: int, db: DbConn) -> Response:
    """Delete an investment account and its monthly snapshots."""
    deleted = await delete_investment_account(db, account_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Investment account not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/investments/snapshots", response_model=list[AssetSnapshotResponse])
async def get_asset_snapshots(
    db: DbConn,
    month: Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}$")] = None,
    account_id: Annotated[int | None, Query(ge=1)] = None,
) -> list[AssetSnapshotResponse]:
    """List monthly market value snapshots filtered by month and/or account."""
    return await list_asset_snapshots(db, month_str=month, account_id=account_id)


@router.put("/investments/snapshots", response_model=AssetSnapshotResponse)
async def put_asset_snapshot(
    payload: AssetSnapshotUpsert,
    db: DbConn,
) -> AssetSnapshotResponse:
    """Upsert a monthly market value snapshot for an investment account."""
    try:
        return await upsert_asset_snapshot(db, payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/investments/snapshots/{snapshot_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_asset_snapshot(snapshot_id: int, db: DbConn) -> Response:
    """Delete a specific monthly investment snapshot."""
    deleted = await delete_asset_snapshot(db, snapshot_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Asset snapshot not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
