"""Multi-account investment and monthly snapshot CRUD with Firefly binding guardrails."""

from __future__ import annotations

import calendar
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

import aiosqlite

from app.finance.client import FireflyUnavailableError
from app.finance.client_reports import fetch_accounts_as_of
from app.finance.investment_valuation import evaluate_investments_for_month
from app.finance.report_schemas import (
    AssetSnapshotResponse,
    AssetSnapshotUpsert,
    FireflyAccountPreview,
    InvestmentAccountCreate,
    InvestmentAccountResponse,
    InvestmentAccountUpdate,
)
from app.finance.service import _build_firefly_client

Q2 = Decimal("0.01")
__all__ = [
    "create_investment_account",
    "delete_asset_snapshot",
    "delete_investment_account",
    "evaluate_investments_for_month",
    "list_asset_snapshots",
    "list_firefly_accounts_for_linking",
    "list_investment_accounts",
    "update_investment_account",
    "upsert_asset_snapshot",
]


def _dec(raw: object) -> Decimal:
    try:
        return Decimal(str(raw).strip())
    except (InvalidOperation, ValueError, TypeError, AttributeError) as exc:
        raise ValueError(f"Invalid decimal value: {raw}") from exc


def _q2_float(val: Decimal) -> float:
    return float(val.quantize(Q2, rounding=ROUND_HALF_UP))


def _month_end_iso(month_str: str) -> str:
    year, month = (int(p) for p in month_str.split("-"))
    return date(year, month, calendar.monthrange(year, month)[1]).isoformat()


def _row_to_account(row: aiosqlite.Row) -> InvestmentAccountResponse:
    return InvestmentAccountResponse(
        id=int(row["id"]),
        name=str(row["name"]),
        currency=str(row["currency"]).upper(),
        firefly_account_id=str(row["firefly_account_id"]) if row["firefly_account_id"] else None,
        firefly_account_name=str(row["firefly_account_name"]) if row["firefly_account_name"] else None,
        firefly_account_type=str(row["firefly_account_type"] or "none"),  # type: ignore[arg-type]
        included_in_firefly_net_worth=bool(row["included_in_firefly_net_worth"]),
        is_active=bool(row["is_active"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


def _row_to_snapshot(row: aiosqlite.Row) -> AssetSnapshotResponse:
    return AssetSnapshotResponse(
        id=int(row["id"]),
        account_id=int(row["account_id"]),
        snapshot_month=str(row["snapshot_month"]),
        market_value=str(row["market_value"]),
        cost_basis_override=str(row["cost_basis_override"]) if row["cost_basis_override"] is not None else None,
        note=str(row["note"] or ""),
        updated_at=str(row["updated_at"]),
    )


async def list_firefly_accounts_for_linking(
    db: aiosqlite.Connection,
    month_str: str | None = None,
    account_type: str = "asset",
) -> list[FireflyAccountPreview]:
    """List Firefly asset or expense accounts as of a month-end for investment account binding."""
    ff, _ = await _build_firefly_client(db)
    as_of = _month_end_iso(month_str) if month_str else date.today().isoformat()
    acct_type = "expense" if account_type == "expense" else "asset"
    raw = await fetch_accounts_as_of(ff, as_of_date=as_of, account_type=acct_type)
    return [
        FireflyAccountPreview(
            id=item["id"],
            name=item["name"],
            currency_code=item["currency_code"],
            account_type=acct_type,  # type: ignore[arg-type]
            current_balance=_q2_float(item["current_balance"]),
            include_net_worth=bool(item["include_net_worth"]),
            as_of_date=as_of,
        )
        for item in raw
    ]


async def _validate_firefly_binding(
    db: aiosqlite.Connection,
    *,
    currency: str,
    ff_id: str | None,
    ff_name: str | None,
    ff_type: str,
    in_nw: bool,
) -> tuple[str, str | None, str | None, bool]:
    """Force included_in_firefly_net_worth=False on expense/none and prevent currency mismatch."""
    if ff_type != "asset" or not ff_id:
        return currency, (ff_id if ff_type != "none" else None), (ff_name if ff_type != "none" else None), False
    try:
        ff, _ = await _build_firefly_client(db)
        accounts = await fetch_accounts_as_of(ff, account_type="asset")
    except FireflyUnavailableError:
        return currency, ff_id, ff_name, in_nw

    matched = next((a for a in accounts if a["id"] == str(ff_id)), None)
    if matched is None:
        return currency, ff_id, ff_name, in_nw
    ff_curr = str(matched["currency_code"]).upper()
    if currency and ff_curr and currency != ff_curr:
        raise ValueError(
            f"Currency mismatch: investment account currency '{currency}' does not match "
            f"linked Firefly asset account '{matched['name']}' ({ff_curr})."
        )
    return ff_curr or currency, ff_id, (ff_name or str(matched["name"])), bool(matched["include_net_worth"])


async def list_investment_accounts(
    db: aiosqlite.Connection,
    *,
    include_inactive: bool = False,
) -> list[InvestmentAccountResponse]:
    sql = "SELECT * FROM investment_accounts" + ("" if include_inactive else " WHERE is_active = 1") + " ORDER BY id ASC"
    return [_row_to_account(r) for r in await (await db.execute(sql)).fetchall()]


async def create_investment_account(
    db: aiosqlite.Connection,
    payload: InvestmentAccountCreate,
) -> InvestmentAccountResponse:
    currency, ff_id, ff_name, in_nw = await _validate_firefly_binding(
        db,
        currency=payload.currency,
        ff_id=payload.firefly_account_id,
        ff_name=payload.firefly_account_name,
        ff_type=payload.firefly_account_type,
        in_nw=payload.included_in_firefly_net_worth,
    )
    cur = await db.execute(
        """
        INSERT INTO investment_accounts (
            name, currency, firefly_account_id, firefly_account_name,
            firefly_account_type, included_in_firefly_net_worth, is_active,
            created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, 1, datetime('now'), datetime('now'))
        """,
        (payload.name.strip(), currency, ff_id, ff_name, payload.firefly_account_type, int(in_nw)),
    )
    await db.commit()
    row = await (await db.execute("SELECT * FROM investment_accounts WHERE id = ?", (cur.lastrowid,))).fetchone()
    assert row is not None
    return _row_to_account(row)


async def update_investment_account(
    db: aiosqlite.Connection,
    account_id: int,
    payload: InvestmentAccountUpdate,
) -> InvestmentAccountResponse | None:
    existing = await (await db.execute("SELECT * FROM investment_accounts WHERE id = ?", (account_id,))).fetchone()
    if not existing:
        return None
    ex = dict(existing)
    name = payload.name.strip() if payload.name is not None else str(ex["name"])
    raw_curr = payload.currency if payload.currency is not None else str(ex["currency"])
    ff_type = payload.firefly_account_type if payload.firefly_account_type is not None else str(ex["firefly_account_type"])
    ff_id = payload.firefly_account_id if "firefly_account_id" in payload.model_fields_set else ex["firefly_account_id"]
    ff_name = payload.firefly_account_name if "firefly_account_name" in payload.model_fields_set else ex["firefly_account_name"]
    in_nw = (
        payload.included_in_firefly_net_worth
        if payload.included_in_firefly_net_worth is not None
        else bool(ex["included_in_firefly_net_worth"])
    )
    is_active = int(payload.is_active) if payload.is_active is not None else int(ex["is_active"])
    currency, ff_id, ff_name, resolved_in_nw = await _validate_firefly_binding(
        db, currency=raw_curr, ff_id=ff_id, ff_name=ff_name, ff_type=ff_type, in_nw=in_nw
    )
    await db.execute(
        """
        UPDATE investment_accounts
        SET name = ?, currency = ?, firefly_account_id = ?, firefly_account_name = ?,
            firefly_account_type = ?, included_in_firefly_net_worth = ?, is_active = ?,
            updated_at = datetime('now')
        WHERE id = ?
        """,
        (name, currency, ff_id, ff_name, ff_type, int(resolved_in_nw), is_active, account_id),
    )
    await db.commit()
    row = await (await db.execute("SELECT * FROM investment_accounts WHERE id = ?", (account_id,))).fetchone()
    return _row_to_account(row) if row else None


async def delete_investment_account(db: aiosqlite.Connection, account_id: int) -> bool:
    await db.execute("DELETE FROM external_asset_snapshots WHERE account_id = ?", (account_id,))
    cur = await db.execute("DELETE FROM investment_accounts WHERE id = ?", (account_id,))
    await db.commit()
    return (cur.rowcount or 0) > 0


async def upsert_asset_snapshot(db: aiosqlite.Connection, payload: AssetSnapshotUpsert) -> AssetSnapshotResponse:
    acc = await (await db.execute("SELECT id FROM investment_accounts WHERE id = ?", (payload.account_id,))).fetchone()
    if not acc:
        raise KeyError(f"Investment account {payload.account_id} not found")
    mv_dec = _dec(payload.market_value)
    if mv_dec < 0:
        raise ValueError("market_value must be non-negative")
    cb_str: str | None = None
    if payload.cost_basis_override is not None and str(payload.cost_basis_override).strip() != "":
        cb_dec = _dec(payload.cost_basis_override)
        if cb_dec < 0:
            raise ValueError("cost_basis_override must be non-negative")
        cb_str = str(cb_dec)
    await db.execute(
        """
        INSERT INTO external_asset_snapshots (
            account_id, snapshot_month, market_value, cost_basis_override, note, updated_at
        )
        VALUES (?, ?, ?, ?, ?, datetime('now'))
        ON CONFLICT(account_id, snapshot_month) DO UPDATE SET
            market_value = excluded.market_value,
            cost_basis_override = excluded.cost_basis_override,
            note = excluded.note,
            updated_at = datetime('now')
        """,
        (payload.account_id, payload.snapshot_month, str(mv_dec), cb_str, payload.note.strip()),
    )
    await db.commit()
    row = await (
        await db.execute(
            "SELECT * FROM external_asset_snapshots WHERE account_id = ? AND snapshot_month = ?",
            (payload.account_id, payload.snapshot_month),
        )
    ).fetchone()
    assert row is not None
    return _row_to_snapshot(row)


async def list_asset_snapshots(
    db: aiosqlite.Connection,
    *,
    month_str: str | None = None,
    account_id: int | None = None,
) -> list[AssetSnapshotResponse]:
    sql = "SELECT * FROM external_asset_snapshots WHERE 1=1"
    params: list[object] = []
    if month_str:
        sql += " AND snapshot_month = ?"
        params.append(month_str)
    if account_id is not None:
        sql += " AND account_id = ?"
        params.append(account_id)
    sql += " ORDER BY snapshot_month DESC, account_id ASC"
    return [_row_to_snapshot(r) for r in await (await db.execute(sql, params)).fetchall()]


async def delete_asset_snapshot(db: aiosqlite.Connection, snapshot_id: int) -> bool:
    cur = await db.execute("DELETE FROM external_asset_snapshots WHERE id = ?", (snapshot_id,))
    await db.commit()
    return (cur.rowcount or 0) > 0
