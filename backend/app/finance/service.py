"""Finance business logic: multi-currency summary, account/currency options, and recording."""

from collections import defaultdict
from datetime import date
from typing import Any, Literal

import aiosqlite

from app.core.config import get_settings
from app.core.events import TransactionRecordedEvent, event_bus
from app.core.security import decrypt_secret
from app.finance import series as finance_series
from app.finance.client import FireflyClient
from app.finance.schemas import (
    AssetAccountOption,
    CategorySummaryItem,
    CurrencyOption,
    FinanceOptionsResponse,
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
    currency = (mapping.get("currency") or "TWD").upper()
    return FireflyClient(base_url=base_url, api_token=token), currency


async def get_finance_options(db: aiosqlite.Connection) -> FinanceOptionsResponse:
    """Query Firefly III for active asset accounts, enabled currencies, and categories."""
    client, default_currency = await _build_firefly_client(db)
    raw_accounts = await client.list_asset_accounts()
    raw_currencies = await client.list_currencies()
    raw_categories = await client.list_categories()
    raw_tags = await client.list_tags()

    accounts: list[AssetAccountOption] = []
    for item in raw_accounts:
        attrs = item.get("attributes", {})
        if attrs.get("active", True) is False:
            continue
        try:
            bal = float(attrs.get("current_balance", 0.0))
        except (TypeError, ValueError):
            bal = 0.0
        accounts.append(
            AssetAccountOption(
                id=str(item.get("id", "")),
                name=str(attrs.get("name", "Cash")),
                currency_code=str(attrs.get("currency_code") or default_currency).upper(),
                currency_symbol=str(attrs.get("currency_symbol") or "$"),
                current_balance=round(bal, 2),
            )
        )

    currencies: list[CurrencyOption] = []
    for item in raw_currencies:
        attrs = item.get("attributes", {})
        if attrs.get("enabled", True) is False:
            continue
        currencies.append(
            CurrencyOption(
                code=str(attrs.get("code", default_currency)).upper(),
                name=str(attrs.get("name", default_currency)),
                symbol=str(attrs.get("symbol", "$")),
            )
        )

    categories = [
        str(item.get("attributes", {}).get("name", "")).strip()
        for item in raw_categories
        if str(item.get("attributes", {}).get("name", "")).strip()
    ]
    tags = [str(t).strip() for t in raw_tags if str(t).strip()]
    return FinanceOptionsResponse(
        default_currency=default_currency,
        accounts=accounts,
        currencies=currencies,
        categories=categories,
        tags=tags,
    )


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
    currency: str | None = None,
    reference_date: date | None = None,
) -> FinanceSummaryResponse:
    """Compute spending summary strictly filtered by a single currency (never mix currencies)."""
    client, default_currency = await _build_firefly_client(db)
    target_currency = (currency or default_currency).strip().upper()
    tz_name = await finance_series.get_user_timezone(db)
    today = reference_date or finance_series.resolve_local_today(tz_name)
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

    all_splits = _extract_splits(month_tx_raw)
    observed_currencies: set[str] = {default_currency, target_currency}
    for sp in all_splits:
        code = str(sp.get("currency_code") or default_currency).strip().upper()
        if code:
            observed_currencies.add(code)

    month_splits = [
        sp
        for sp in all_splits
        if str(sp.get("currency_code") or default_currency).strip().upper() == target_currency
    ]
    today_splits = [
        sp for sp in month_splits if str(sp.get("date", "")).startswith(today_str)
    ]

    month_spent = round(sum(abs(float(sp.get("amount", 0.0))) for sp in month_splits), 2)
    today_spent = round(sum(abs(float(sp.get("amount", 0.0))) for sp in today_splits), 2)

    month_budget = 0.0
    for b_item in budgets_raw:
        b_attrs = b_item.get("attributes", {})
        b_curr = str(b_attrs.get("currency_code") or default_currency).strip().upper()
        if b_curr != target_currency:
            continue
        try:
            month_budget += float(b_attrs.get("amount", 0.0))
        except (TypeError, ValueError):
            continue
    month_budget = round(month_budget, 2)
    month_remaining = round(month_budget - month_spent, 2) if month_budget > 0 else 0.0

    target_splits = today_splits if range_type == "today" else month_splits
    top_categories = aggregate_top_categories(target_splits)
    daily_series = finance_series.build_daily_series(month_splits, today, tz_name)

    return FinanceSummaryResponse(
        range_type=range_type,
        currency=target_currency,
        available_currencies=sorted(observed_currencies),
        today_spent=today_spent,
        month_spent=month_spent,
        month_budget=month_budget,
        month_remaining=month_remaining,
        top_categories=top_categories,
        daily_series=daily_series,
    )


async def record_transaction(
    db: aiosqlite.Connection,
    payload: TransactionCreateRequest,
) -> TransactionResponse:
    """Write a transaction to Firefly III and publish TransactionRecordedEvent to EventBus."""
    client, default_currency = await _build_firefly_client(db)
    tx_date = payload.date or date.today().isoformat()
    currency = (payload.currency or default_currency).strip().upper()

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
                "tags": payload.tags if payload.tags else [],
            }
        ],
    }

    created = await client.create_transaction(firefly_body)
    tx_id = str(created.get("data", {}).get("id", "0"))

    if payload.tx_type == "withdrawal":
        summary = await get_finance_summary(db, range_type="month", currency=currency)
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
        source_name=payload.source_name,
        destination_name=payload.destination_name,
        tags=payload.tags,
    )
