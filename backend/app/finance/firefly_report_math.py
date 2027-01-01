"""Pure Decimal parsing, FX conversion, and category ranking helpers for Firefly III reports."""

from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from app.finance.fx_rates import (
    FxSnapshot,
    convert_to_base_decimal,
    get_display_rate_to_base,
)

Q2 = Decimal("0.01")
Q1 = Decimal("0.1")


def q2(val: Decimal) -> float:
    return float(val.quantize(Q2, rounding=ROUND_HALF_UP))


def q1(val: Decimal) -> float:
    return float(val.quantize(Q1, rounding=ROUND_HALF_UP))


def to_dec(raw: Any) -> Decimal:
    try:
        return Decimal(str(raw).strip())
    except (InvalidOperation, ValueError, TypeError, AttributeError):
        return Decimal(0)


def month_bounds(month_str: str) -> tuple[str, str]:
    y, m = (int(p) for p in month_str.split("-"))
    last_day = calendar.monthrange(y, m)[1]
    return date(y, m, 1).isoformat(), date(y, m, last_day).isoformat()


def shift_month(month_str: str, offset: int) -> str:
    y, m = (int(p) for p in month_str.split("-"))
    idx = y * 12 + (m - 1) + offset
    return f"{idx // 12:04d}-{(idx % 12) + 1:02d}"


def month_span(start_date: str, end_date: str) -> list[str]:
    cur = start_date[:7]
    end_m = end_date[:7]
    months: list[str] = []
    while cur <= end_m and len(months) < 24:
        months.append(cur)
        cur = shift_month(cur, 1)
    return months


def parse_summary_basic(raw: dict[str, Any]) -> dict[str, dict[str, Decimal]]:
    """Parse /api/v1/summary/basic using monetary_value ONLY; negate spent, keep balance/net-worth signs."""
    by_curr: dict[str, dict[str, Decimal]] = defaultdict(
        lambda: {
            "spent": Decimal(0),
            "earned": Decimal(0),
            "balance": Decimal(0),
            "net_worth": Decimal(0),
        }
    )
    prefix_map = (
        ("spent-in-", "spent"),
        ("earned-in-", "earned"),
        ("balance-in-", "balance"),
        ("net-worth-in-", "net_worth"),
    )
    for key, entry in raw.items():
        if not isinstance(entry, dict):
            continue
        matched_field: str | None = None
        suffix_code = ""
        for prefix, field_name in prefix_map:
            if key.startswith(prefix):
                matched_field = field_name
                suffix_code = key[len(prefix) :].strip().upper()
                break
        if matched_field is None:
            continue
        code = str(entry.get("currency_code") or suffix_code).strip().upper()
        if not code:
            continue
        mv = to_dec(entry.get("monetary_value", "0"))
        if matched_field == "spent":
            by_curr[code]["spent"] = -mv
        else:
            by_curr[code][matched_field] = mv
    return dict(by_curr)


def build_top_categories_by_currency(
    insights: list[dict[str, Any]],
    limit: int = 5,
) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, dict[str, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
    for item in insights:
        grouped[item["currency_code"]][item["category"]] += item["amount"]
    out: dict[str, list[dict[str, Any]]] = {}
    for code, cats in grouped.items():
        total = sum(cats.values(), Decimal(0))
        ranked = sorted(cats.items(), key=lambda kv: kv[1], reverse=True)[:limit]
        out[code] = [
            {
                "name": name,
                "amount": q2(amt),
                "pct": int(((amt / total) * Decimal(100)).quantize(Decimal(1), rounding=ROUND_HALF_UP))
                if total > 0
                else 0,
            }
            for name, amt in ranked
        ]
    return out


def build_top_categories_base(
    insights: list[dict[str, Any]],
    fx_snap: FxSnapshot,
    limit: int = 5,
) -> list[dict[str, Any]]:
    totals: dict[str, Decimal] = defaultdict(Decimal)
    for item in insights:
        conv = convert_to_base_decimal(item["amount"], item["currency_code"], fx_snap)
        if conv is not None and conv > 0:
            totals[item["category"]] += conv
    grand = sum(totals.values(), Decimal(0))
    ranked = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:limit]
    return [
        {
            "name": name,
            "amount": q2(amt),
            "pct": int(((amt / grand) * Decimal(100)).quantize(Decimal(1), rounding=ROUND_HALF_UP))
            if grand > 0
            else 0,
        }
        for name, amt in ranked
    ]


def convert_month_summary(
    summary_by_curr: dict[str, dict[str, Decimal]],
    fx_snap: FxSnapshot,
) -> tuple[Decimal, Decimal, Decimal, Decimal, list[str], dict[str, dict[str, float]]]:
    income_b = Decimal(0)
    spent_b = Decimal(0)
    balance_b = Decimal(0)
    nw_b = Decimal(0)
    unconverted: set[str] = set()
    by_curr_out: dict[str, dict[str, float]] = {}

    for code, vals in sorted(summary_by_curr.items()):
        spent, earned, bal, nw = vals["spent"], vals["earned"], vals["balance"], vals["net_worth"]
        if spent == 0 and earned == 0 and bal == 0 and nw == 0:
            continue
        by_curr_out[code] = {
            "spent": q2(spent),
            "income": q2(earned),
            "net_savings": q2(bal),
            "net_worth": q2(nw),
        }
        c_inc = convert_to_base_decimal(earned, code, fx_snap)
        c_spt = convert_to_base_decimal(spent, code, fx_snap)
        c_bal = convert_to_base_decimal(bal, code, fx_snap)
        c_nw = convert_to_base_decimal(nw, code, fx_snap)
        if c_inc is None or c_spt is None or c_bal is None or c_nw is None:
            unconverted.add(code)
            continue
        income_b += c_inc
        spent_b += c_spt
        balance_b += c_bal
        nw_b += c_nw
    return income_b, spent_b, balance_b, nw_b, sorted(unconverted), by_curr_out


def fx_reference_dict(currencies: set[str], fx_snap: FxSnapshot) -> dict[str, float]:
    refs: dict[str, float] = {}
    for code in sorted(currencies):
        if code == fx_snap.base_currency:
            continue
        rate = get_display_rate_to_base(code, fx_snap)
        if rate is not None:
            refs[code] = float(rate.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))
    return refs
