"""Finance business logic: transaction recording, top-4 category aggregation, and events."""

from collections import defaultdict
from datetime import date
from typing import Any, Literal

import aiosqlite

from app.core.config import get_settings
from app.core.events import TransactionRecordedEvent, event_bus
from app.core.security import decrypt_secret
from app.finance.client import FireflyClient
from app.finance.schemas import (
    CategorySummaryItem,
    FinanceSummaryResponse,
    TransactionCreateRequest,
    TransactionResponse,
)

CATEGORY_PALETTE = ("#F97316", "#3B82F6", "#A855F7", "#64748B")


async def _build_firefly_client(db: aiosqlite.Connection) -> tuple[FireflyClient, str]:
    """Load Firefly URL, PAT, and default currency from SQLite or .env settings."""
    env = get_settings()
    cursor = await db.execute(
        """
        SELECT key, value, is_secret FROM app_settings
        WHERE key IN ('firefly_base_url', 'firefly_api_token', 'currency')
        """
    )
    rows = await cursor.fetchall()
    mapping: dict[str, str] = {}
    for row in rows:
        val = decrypt_secret(row["value"]) if row["is_secret"] else row["value"]
        mapping[row["key"]] = val

    base_url = mapping.get("firefly_base_url", env.firefly_base_url)
    token = mapping.get("firefly_api_token", env.firefly_api_token)
    currency = mapping.get("currency") or "TWD"
    return FireflyClient(base_url=base_url, api_token=token), currency


def _extract_splits(raw_transactions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Flatten Firefly III transaction groups into individual split items."""
    splits: list[dict[str, Any]] = []
    for item in raw_transactions:
        attrs = item.get("attributes", {})
        tx_list = attrs.get("transactions", [])
        if isinstance(tx_list, list):
            splits.extend(tx_list)
    return splits


def aggregate_top_categories(splits: list[dict[str, Any]]) -> list[CategorySummaryItem]:
    """Aggregate expense splits into at most 4 categories, merging the rest into '其他'."""
    totals: dict[str, float] = defaultdict(float)
    for split in splits:
        try:
            amt = abs(float(split.get("amount", 0.0)))
        except (TypeError, ValueError):
            amt = 0.0
        if amt <= 0:
            continue
        cat_name = str(split.get("category_name") or "其他").strip() or "其他"
        totals[cat_name] += amt

    grand_total = sum(totals.values())
    if grand_total <= 0:
        return []

    sorted_cats = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
    if len(sorted_cats) > 4:
        top_three = sorted_cats[:3]
        other_amt = sum(amt for _, amt in sorted_cats[3:])
        existing_other = dict(top_three).get("其他", 0.0)
        if existing_other > 0:
            merged: list[tuple[str, float]] = [
                (k, v + other_amt if k == "其他" else v) for k, v in top_three
            ]
        else:
            merged = [*top_three, ("其他", other_amt)]
    else:
        merged = sorted_cats

    items: list[CategorySummaryItem] = []
    pct_sum = 0
    for idx, (name, amt) in enumerate(merged):
        rounded_amt = round(amt, 2)
        if idx == len(merged) - 1:
            pct = max(0, min(100, 100 - pct_sum))
        else:
            pct = max(0, min(100, round((amt / grand_total) * 100)))
            pct_sum += pct
        items.append(
            CategorySummaryItem(
                name=name[:8],
                amount=rounded_amt,
                pct=pct,
                color=CATEGORY_PALETTE[min(idx, len(CATEGORY_PALETTE) - 1)],
            )
        )
    return items


async def get_finance_summary(
    db: aiosqlite.Connection,
    range_type: Literal["today", "month"] = "month",
    reference_date: date | None = None,
) -> FinanceSummaryResponse:
    """Compute today's spending, monthly spending, budget remaining, and top-4 categories."""
    client, default_currency = await _build_firefly_client(db)
    today = reference_date or date.today()
    today_str = today.isoformat()
    month_start_str = today.replace(day=1).isoformat()

    month_tx_raw = await client.list_transactions(
        start_date=month_start_str,
        end_date=today_str,
        tx_type="withdrawal",
    )
    budgets_raw = await client.list_available_budgets(
        start_date=month_start_str,
        end_date=today_str,
    )

    month_splits = _extract_splits(month_tx_raw)
    today_splits = [
        sp for sp in month_splits if str(sp.get("date", "")).startswith(today_str)
    ]

    month_spent = round(
        sum(abs(float(sp.get("amount", 0.0))) for sp in month_splits),
        2,
    )
    today_spent = round(
        sum(abs(float(sp.get("amount", 0.0))) for sp in today_splits),
        2,
    )

    month_budget = 0.0
    for b_item in budgets_raw:
        b_attrs = b_item.get("attributes", {})
        try:
            month_budget += float(b_attrs.get("amount", 0.0))
        except (TypeError, ValueError):
            continue
    month_budget = round(month_budget, 2)
    month_remaining = round(month_budget - month_spent, 2) if month_budget > 0 else 0.0

    target_splits = today_splits if range_type == "today" else month_splits
    top_categories = aggregate_top_categories(target_splits)

    return FinanceSummaryResponse(
        range_type=range_type,
        currency=default_currency,
        today_spent=today_spent,
        month_spent=month_spent,
        month_budget=month_budget,
        month_remaining=month_remaining,
        top_categories=top_categories,
    )


async def record_transaction(
    db: aiosqlite.Connection,
    payload: TransactionCreateRequest,
) -> TransactionResponse:
    """Write a transaction to Firefly III and publish TransactionRecordedEvent to EventBus."""
    client, default_currency = await _build_firefly_client(db)
    tx_date = payload.date or date.today().isoformat()
    currency = payload.currency or default_currency

    firefly_body = {
        "error_if_duplicate_hash": False,
        "apply_rules": True,
        "fire_webhooks": True,
        "transactions": [
            {
                "type": payload.tx_type,
                "date": tx_date,
                "amount": f"{payload.amount:.2f}",
                "description": payload.title,
                "category_name": payload.category,
                "currency_code": currency,
                "source_name": payload.source_name,
                "destination_name": payload.destination_name,
            }
        ],
    }

    created = await client.create_transaction(firefly_body)
    tx_id = str(created.get("data", {}).get("id", "0"))

    summary = await get_finance_summary(db, range_type="month")
    await event_bus.publish(
        TransactionRecordedEvent(
            title=payload.title,
            amount=payload.amount,
            category=payload.category,
            currency=currency,
            today_spent=summary.today_spent,
            month_budget=summary.month_budget,
            month_remaining=summary.month_remaining,
            top_categories=[item.model_dump() for item in summary.top_categories],
        )
    )

    return TransactionResponse(
        id=tx_id,
        title=payload.title,
        amount=payload.amount,
        category=payload.category,
        tx_type=payload.tx_type,
        currency=currency,
        date=tx_date,
    )
