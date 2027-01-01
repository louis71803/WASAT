"""Semaphore(4) batch Firefly fetcher and dual-tier TTL cache for monthly/annual reports."""

from __future__ import annotations

import asyncio
import time
from datetime import date
from decimal import Decimal
from typing import Any

import aiosqlite
import httpx

from app.finance.client import FireflyClient
from app.finance.client_reports import fetch_accounts_as_of, fetch_summary_basic
from app.finance.firefly_report_math import (
    convert_month_summary,
    month_bounds,
    parse_summary_basic,
    q1,
    q2,
)
from app.finance.fx_rates import FxSnapshot
from app.finance.investment_valuation import evaluate_investments_for_month
from app.finance.investments import list_investment_accounts

CLOSED_MONTH_TTL_SEC = 1200.0
CURRENT_MONTH_TTL_SEC = 90.0
_REPORT_CACHE: dict[tuple[str, str, str, str], tuple[float, Any]] = {}


def clear_firefly_report_cache() -> None:
    """Clear in-memory Firefly report cache (used by tests and forced recalculation)."""
    _REPORT_CACHE.clear()


def _cache_ttl(end_iso: str) -> float:
    return CLOSED_MONTH_TTL_SEC if end_iso < date.today().isoformat() else CURRENT_MONTH_TTL_SEC


async def _cached_fetch_month_summary(
    ff: FireflyClient,
    start_iso: str,
    end_iso: str,
    *,
    sem: asyncio.Semaphore,
    http_client: httpx.AsyncClient,
    bypass_cache: bool,
) -> dict[str, dict[str, Decimal]]:
    key = ("summary", ff.base_url, start_iso, end_iso)
    now_mono = time.monotonic()
    if not bypass_cache and key in _REPORT_CACHE:
        exp, cached = _REPORT_CACHE[key]
        if now_mono < exp:
            return cached
    async with sem:
        raw = await fetch_summary_basic(ff, start_iso, end_iso, http_client=http_client)
    parsed = parse_summary_basic(raw)
    _REPORT_CACHE[key] = (now_mono + _cache_ttl(end_iso), parsed)
    return parsed


async def _cached_fetch_month_accounts(
    ff: FireflyClient,
    as_of_iso: str,
    account_types: set[str],
    *,
    sem: asyncio.Semaphore,
    http_client: httpx.AsyncClient,
    bypass_cache: bool,
) -> dict[str, dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    for acc_type in sorted(account_types):
        key = (f"accounts:{acc_type}", ff.base_url, as_of_iso, as_of_iso)
        now_mono = time.monotonic()
        rows = None
        if not bypass_cache and key in _REPORT_CACHE:
            exp, cached = _REPORT_CACHE[key]
            if now_mono < exp:
                rows = cached
        if rows is None:
            async with sem:
                rows = await fetch_accounts_as_of(
                    ff, as_of_date=as_of_iso, account_type=acc_type, http_client=http_client
                )
            _REPORT_CACHE[key] = (now_mono + _cache_ttl(as_of_iso), rows)
        for item in rows:
            merged[str(item["id"])] = item
    return merged


async def fetch_months_bundle(
    db: aiosqlite.Connection,
    ff: FireflyClient,
    months: list[str],
    fx_snap: FxSnapshot,
    *,
    bypass_cache: bool,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, dict[str, Decimal]]], list[dict[str, Any]], set[str]]:
    """Concurrently fetch monthly summaries + dated investment accounts with Semaphore(4)."""
    active_investments = await list_investment_accounts(db, include_inactive=False)
    needed_acc_types = {
        a.firefly_account_type for a in active_investments if a.firefly_account_type in ("asset", "expense")
    }
    sem = asyncio.Semaphore(4)
    async with httpx.AsyncClient(timeout=ff.timeout) as http_client:
        sum_tasks = [
            _cached_fetch_month_summary(
                ff, *month_bounds(m), sem=sem, http_client=http_client, bypass_cache=bypass_cache
            )
            for m in months
        ]
        summaries = await asyncio.gather(*sum_tasks)
        if needed_acc_types:
            acc_tasks = [
                _cached_fetch_month_accounts(
                    ff, month_bounds(m)[1], needed_acc_types, sem=sem, http_client=http_client, bypass_cache=bypass_cache
                )
                for m in months
            ]
            accounts_per_month = await asyncio.gather(*acc_tasks)
        else:
            accounts_per_month = [{} for _ in months]

    summary_map = dict(zip(months, summaries, strict=True))
    trend_points: list[dict[str, Any]] = []
    observed_currencies: set[str] = {a.currency for a in active_investments}
    last_valuations: list[dict[str, Any]] = []

    for idx, m in enumerate(months):
        s_map = summaries[idx]
        observed_currencies.update(s_map.keys())
        inc_b, spt_b, bal_b, nw_b, unconv_ff, by_curr_out = convert_month_summary(s_map, fx_snap)
        vals, inv_delta_b, unconv_inv = await evaluate_investments_for_month(
            db, active_investments, m, fx_snap, accounts_per_month[idx], sync_live_flags=(idx == len(months) - 1)
        )
        all_unconv = sorted(set(unconv_ff) | set(unconv_inv))
        total_nw_b = nw_b + inv_delta_b
        sr = q1((bal_b / inc_b) * Decimal(100)) if inc_b > 0 else None
        trend_points.append(
            {
                "month": m,
                "income_base": q2(inc_b),
                "spent_base": q2(spt_b),
                "net_savings_base": q2(bal_b),
                "savings_rate_pct": sr,
                "firefly_net_worth_base": q2(nw_b),
                "total_net_worth_base": q2(total_nw_b),
                "investment_delta_base": q2(inv_delta_b),
                "by_currency": by_curr_out,
                "unconverted_currencies": all_unconv,
            }
        )
        if idx == len(months) - 1:
            last_valuations = [v.model_dump() for v in vals]
    return trend_points, summary_map, last_valuations, observed_currencies
