"""Monthly and annual Firefly III consolidated financial report builders (Decimal precision)."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Any

import aiosqlite

from app.finance.client import FireflyUnavailableError
from app.finance.client_reports import fetch_expense_category_insights
from app.finance.firefly_report_fetch import (
    clear_firefly_report_cache,
    fetch_months_bundle,
)
from app.finance.firefly_report_math import (
    build_top_categories_base,
    build_top_categories_by_currency,
    fx_reference_dict,
    month_bounds,
    month_span,
    q1,
    q2,
    shift_month,
    to_dec,
)
from app.finance.fx_rates import get_fx_rates
from app.finance.service import _build_firefly_client

LOW_BASE_RATIO = Decimal("0.05")
HIGH_PCT_THRESHOLD = Decimal(300)

__all__ = [
    "build_annual_financial_bundle",
    "build_monthly_financial_bundle",
    "clear_firefly_report_cache",
]


async def build_monthly_financial_bundle(
    db: aiosqlite.Connection,
    month_str: str,
    *,
    history_months: int = 6,
    bypass_cache: bool = False,
) -> dict[str, Any]:
    """Build monthly active-currency stats, low-base protection, 6-month trend, and investments."""
    start_iso, end_iso = month_bounds(month_str)
    months = [shift_month(month_str, -i) for i in range(max(2, history_months) - 1, -1, -1)]
    prev_month = shift_month(month_str, -1)

    try:
        ff, _ = await _build_firefly_client(db)
        ff._ensure_configured()
        fx_snap = await get_fx_rates(db)
        trend, summary_map, valuations, observed = await fetch_months_bundle(
            db, ff, months, fx_snap, bypass_cache=bypass_cache
        )
        insights = await fetch_expense_category_insights(ff, start_iso, end_iso)
    except (FireflyUnavailableError, OSError, ValueError):
        return {
            "firefly_available": False,
            "currency_stats": [],
            "consolidated": None,
            "trend_series": [],
            "investments": [],
        }

    cats_by_curr = build_top_categories_by_currency(insights, limit=5)
    cur_map = summary_map.get(month_str, {})
    prev_map = summary_map.get(prev_month, {})
    currency_stats: list[dict[str, Any]] = []

    for code, vals in sorted(cur_map.items()):
        spent, income, net_sav = vals["spent"], vals["earned"], vals["balance"]
        if spent == 0 and income == 0 and net_sav == 0:
            continue
        prev_spent = prev_map.get(code, {}).get("spent", Decimal(0))
        change_pct: float | None = None
        is_low_base = False
        change_note: str | None = None
        if prev_spent > 0 and spent > 0:
            raw_pct = ((spent - prev_spent) / prev_spent) * Decimal(100)
            change_pct = q1(raw_pct)
            if prev_spent < (spent * LOW_BASE_RATIO) or abs(raw_pct) >= HIGH_PCT_THRESHOLD:
                is_low_base = True
                change_note = "較上月大幅變動（上月基期偏低）"
        currency_stats.append(
            {
                "currency": code,
                "total_spent": q2(spent),
                "total_income": q2(income),
                "net_savings": q2(net_sav),
                "top_categories": cats_by_curr.get(code, []),
                "change_vs_last_month_pct": change_pct,
                "is_low_base_comparison": is_low_base,
                "change_vs_last_month_note": change_note,
            }
        )

    latest = trend[-1]
    consolidated = {
        "base_currency": fx_snap.base_currency,
        "total_spent_base": latest["spent_base"],
        "total_income_base": latest["income_base"],
        "net_savings_base": latest["net_savings_base"],
        "savings_rate_pct": latest["savings_rate_pct"],
        "firefly_net_worth_base": latest["firefly_net_worth_base"],
        "total_net_worth_base": latest["total_net_worth_base"],
        "investment_delta_base": latest["investment_delta_base"],
        "top_categories_base": build_top_categories_base(insights, fx_snap, limit=5),
        "fx_reference_rates": fx_reference_dict(observed, fx_snap),
        "fx_fetched_at": fx_snap.fetched_at,
        "fx_is_stale": fx_snap.is_stale,
        "fx_basis": "spot_latest",
        "unconverted_currencies": latest["unconverted_currencies"],
        "trend_series": trend,
        "investments": valuations,
    }
    return {
        "firefly_available": True,
        "currency_stats": currency_stats,
        "consolidated": consolidated,
        "trend_series": trend,
        "investments": valuations,
    }


async def build_annual_financial_bundle(
    db: aiosqlite.Connection,
    year: int,
    start_date: str | None = None,
    end_date: str | None = None,
    *,
    bypass_cache: bool = False,
) -> dict[str, Any]:
    """Build 12-month (or custom span) income/expense & net-worth curves, Top 5 categories, and investments."""
    s_iso = start_date or f"{year}-01-01"
    e_iso = end_date or f"{year}-12-31"
    months = month_span(s_iso, e_iso)

    try:
        ff, _ = await _build_firefly_client(db)
        ff._ensure_configured()
        fx_snap = await get_fx_rates(db)
        trend, summary_map, valuations, observed = await fetch_months_bundle(
            db, ff, months, fx_snap, bypass_cache=bypass_cache
        )
        insights = await fetch_expense_category_insights(ff, s_iso, e_iso)
    except (FireflyUnavailableError, OSError, ValueError):
        _, fallback_curr = await _build_firefly_client(db)
        return {
            "firefly_available": False,
            "base_currency": fallback_curr,
            "currency_totals": [],
            "consolidated": None,
            "monthly_series": [],
            "top_categories_base": [],
            "investments": [],
        }

    curr_acc: dict[str, dict[str, Decimal]] = defaultdict(
        lambda: {"spent": Decimal(0), "income": Decimal(0), "net_savings": Decimal(0)}
    )
    for m_map in summary_map.values():
        for code, vals in m_map.items():
            curr_acc[code]["spent"] += vals["spent"]
            curr_acc[code]["income"] += vals["earned"]
            curr_acc[code]["net_savings"] += vals["balance"]

    currency_totals = [
        {
            "currency": code,
            "total_spent": q2(v["spent"]),
            "total_income": q2(v["income"]),
            "net_savings": q2(v["net_savings"]),
        }
        for code, v in sorted(curr_acc.items())
        if not (v["spent"] == 0 and v["income"] == 0 and v["net_savings"] == 0)
    ]
    total_inc_b = sum((to_dec(pt["income_base"]) for pt in trend), Decimal(0))
    total_spt_b = sum((to_dec(pt["spent_base"]) for pt in trend), Decimal(0))
    total_bal_b = sum((to_dec(pt["net_savings_base"]) for pt in trend), Decimal(0))
    sr = q1((total_bal_b / total_inc_b) * Decimal(100)) if total_inc_b > 0 else None
    end_pt = trend[-1] if trend else {}
    unconv_all = sorted({c for pt in trend for c in pt.get("unconverted_currencies", [])})

    return {
        "firefly_available": True,
        "base_currency": fx_snap.base_currency,
        "currency_totals": currency_totals,
        "consolidated": {
            "base_currency": fx_snap.base_currency,
            "total_spent_base": q2(total_spt_b),
            "total_income_base": q2(total_inc_b),
            "net_savings_base": q2(total_bal_b),
            "savings_rate_pct": sr,
            "firefly_net_worth_base": end_pt.get("firefly_net_worth_base", 0.0),
            "total_net_worth_base": end_pt.get("total_net_worth_base", 0.0),
            "investment_delta_base": end_pt.get("investment_delta_base", 0.0),
            "fx_reference_rates": fx_reference_dict(observed, fx_snap),
            "fx_fetched_at": fx_snap.fetched_at,
            "fx_is_stale": fx_snap.is_stale,
            "fx_basis": "spot_latest",
            "unconverted_currencies": unconv_all,
        },
        "monthly_series": trend,
        "top_categories_base": build_top_categories_base(insights, fx_snap, limit=5),
        "investments": valuations,
    }
