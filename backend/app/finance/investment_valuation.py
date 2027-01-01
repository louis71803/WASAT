"""Deterministic Decimal investment valuation and zero-double-counting net-worth delta engine."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

import aiosqlite

from app.finance.fx_rates import FxSnapshot, convert_to_base_decimal
from app.finance.report_schemas import (
    InvestmentAccountResponse,
    InvestmentAccountValuation,
)

Q2 = Decimal("0.01")
Q1 = Decimal("0.1")


def _dec(raw: object) -> Decimal:
    try:
        return Decimal(str(raw).strip())
    except (InvalidOperation, ValueError, TypeError, AttributeError) as exc:
        raise ValueError(f"Invalid decimal value: {raw}") from exc


def _q2_float(val: Decimal) -> float:
    return float(val.quantize(Q2, rounding=ROUND_HALF_UP))


async def evaluate_investments_for_month(
    db: aiosqlite.Connection,
    accounts: list[InvestmentAccountResponse],
    month_str: str,
    fx_snapshot: FxSnapshot,
    firefly_accounts_map: dict[str, dict[str, Any]],
    *,
    sync_live_flags: bool = True,
) -> tuple[list[InvestmentAccountValuation], Decimal, list[str]]:
    """Compute native PnL/ROI and zero-double-counting base-currency net-worth delta per account."""
    if not accounts:
        return [], Decimal(0), []

    snap_rows = await (
        await db.execute(
            """
            SELECT * FROM external_asset_snapshots
            WHERE snapshot_month <= ?
            ORDER BY account_id ASC, snapshot_month DESC
            """,
            (month_str,),
        )
    ).fetchall()
    latest_by_acc: dict[int, aiosqlite.Row] = {}
    for row in snap_rows:
        aid = int(row["account_id"])
        if aid not in latest_by_acc:
            latest_by_acc[aid] = row

    valuations: list[InvestmentAccountValuation] = []
    total_delta_base = Decimal(0)
    unconverted: set[str] = set()
    flag_updates: list[tuple[int, int]] = []

    for acc in accounts:
        ff_info = firefly_accounts_map.get(str(acc.firefly_account_id)) if acc.firefly_account_id else None
        c_ff: Decimal | None = None
        live_in_nw = False
        if acc.firefly_account_type == "asset":
            if ff_info is not None:
                c_ff = ff_info["current_balance"]
                live_in_nw = bool(ff_info["include_net_worth"])
                if sync_live_flags and live_in_nw != acc.included_in_firefly_net_worth:
                    flag_updates.append((int(live_in_nw), acc.id))
            else:
                live_in_nw = acc.included_in_firefly_net_worth
        elif acc.firefly_account_type == "expense" and ff_info is not None:
            c_ff = abs(ff_info["current_balance"])
            live_in_nw = False

        snap = latest_by_acc.get(acc.id)
        if snap is None:
            # Missing snapshot: NEVER substitute M=0 (would wipe principal from Firefly net worth)
            valuations.append(
                InvestmentAccountValuation(
                    account_id=acc.id,
                    name=acc.name,
                    currency=acc.currency,
                    firefly_account_type=acc.firefly_account_type,
                    included_in_firefly_net_worth=live_in_nw,
                    snapshot_status="missing",
                    cost_basis_firefly=_q2_float(c_ff) if c_ff is not None else None,
                    cost_basis_effective=_q2_float(c_ff) if c_ff is not None else None,
                    net_worth_delta_native=0.0,
                    net_worth_delta_base=0.0,
                )
            )
            continue

        snap_month = str(snap["snapshot_month"])
        status_label = "exact" if snap_month == month_str else "carried_forward"
        m_val = _dec(snap["market_value"])
        override_raw = snap["cost_basis_override"]
        c_override = _dec(override_raw) if (override_raw is not None and str(override_raw).strip() != "") else None
        c_eff = c_override if c_override is not None else c_ff

        pnl_native = (m_val - c_eff) if c_eff is not None else None
        roi_pct = (
            float(((pnl_native / c_eff) * Decimal(100)).quantize(Q1, rounding=ROUND_HALF_UP))
            if (pnl_native is not None and c_eff is not None and c_eff > 0)
            else None
        )

        # Net-worth delta strictly deducts C_FF (Firefly's actual included principal), NEVER C_override
        if acc.firefly_account_type == "asset" and live_in_nw:
            delta_native = (m_val - c_ff) if c_ff is not None else Decimal(0)
        else:
            delta_native = m_val

        delta_base = convert_to_base_decimal(delta_native, acc.currency, fx_snapshot)
        mv_base = convert_to_base_decimal(m_val, acc.currency, fx_snapshot)
        if delta_base is None:
            unconverted.add(acc.currency)
        else:
            total_delta_base += delta_base

        valuations.append(
            InvestmentAccountValuation(
                account_id=acc.id,
                name=acc.name,
                currency=acc.currency,
                firefly_account_type=acc.firefly_account_type,
                included_in_firefly_net_worth=live_in_nw,
                snapshot_status=status_label,  # type: ignore[arg-type]
                snapshot_month_used=snap_month,
                market_value=_q2_float(m_val),
                cost_basis_firefly=_q2_float(c_ff) if c_ff is not None else None,
                cost_basis_effective=_q2_float(c_eff) if c_eff is not None else None,
                unrealized_pnl=_q2_float(pnl_native) if pnl_native is not None else None,
                roi_pct=roi_pct,
                net_worth_delta_native=_q2_float(delta_native),
                net_worth_delta_base=_q2_float(delta_base) if delta_base is not None else None,
                market_value_base=_q2_float(mv_base) if mv_base is not None else None,
            )
        )

    if flag_updates:
        await db.executemany(
            "UPDATE investment_accounts SET included_in_firefly_net_worth = ?, updated_at = datetime('now') WHERE id = ?",
            flag_updates,
        )
        await db.commit()

    return valuations, total_delta_base, sorted(unconverted)
