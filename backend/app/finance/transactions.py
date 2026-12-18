"""Recent transaction listing and one-click delete service (Tier 1 Firefly expansion)."""

from datetime import date, timedelta
from typing import Any

import aiosqlite

from app.finance.client import FireflyUnavailableError
from app.finance.draft_helpers import normalize_account_name
from app.finance.schemas import (
    RecentTransactionItem,
    TransactionResponse,
    TransactionUpdateRequest,
)
from app.finance.service import _build_firefly_client, get_finance_options

UPCOMING_WINDOW_DAYS = 30
IGNORED_TX_TYPES = {"opening balance", "opening_balance", "reconciliation"}


async def list_recent_transactions(
    db: aiosqlite.Connection,
    limit: int = 10,
) -> list[RecentTransactionItem]:
    """Fetch recent transactions up to today + 30 days, filtering out opening balances."""
    client, default_currency = await _build_firefly_client(db)
    safe_limit = max(1, min(50, limit))
    max_date = date.today() + timedelta(days=UPCOMING_WINDOW_DAYS)
    max_date_str = max_date.isoformat()

    raw_items = await client.list_transactions(
        end_date=max_date_str,
        tx_type="all",
        limit=min(50, safe_limit * 2),
    )

    recent: list[RecentTransactionItem] = []
    for item in raw_items:
        tx_id = str(item.get("id", ""))
        attrs = item.get("attributes", {})
        splits = attrs.get("transactions", [])
        if not isinstance(splits, list) or not splits:
            continue
        first = splits[0]
        raw_type = str(first.get("type") or "withdrawal").strip().lower()
        if raw_type in IGNORED_TX_TYPES:
            continue

        tx_date_str = str(first.get("date") or "")[:10]
        if tx_date_str and tx_date_str > max_date_str:
            continue

        raw_tags = first.get("tags", [])
        tags_list = [str(t).strip() for t in raw_tags if str(t).strip()] if isinstance(raw_tags, list) else []

        try:
            amt = abs(float(first.get("amount", 0.0)))
        except (TypeError, ValueError):
            amt = 0.0
        recent.append(
            RecentTransactionItem(
                id=tx_id,
                title=str(first.get("description") or "Untitled"),
                amount=round(amt, 2),
                currency=str(first.get("currency_code") or default_currency).upper(),
                tx_type=str(first.get("type") or "withdrawal"),
                category=str(first.get("category_name") or "其他"),
                source_name=str(first.get("source_name") or ""),
                destination_name=str(first.get("destination_name") or ""),
                tags=tags_list,
                date=tx_date_str,
            )
        )
        if len(recent) >= safe_limit:
            break
    return recent


async def delete_finance_transaction(
    db: aiosqlite.Connection,
    tx_id: str,
) -> None:
    """Delete a mistaken transaction by ID in Firefly III."""
    client, _ = await _build_firefly_client(db)
    await client.delete_transaction(tx_id)


async def update_recorded_transaction(
    db: aiosqlite.Connection,
    tx_id: str,
    payload: TransactionUpdateRequest,
) -> TransactionResponse:
    """Partially update an already recorded Firefly III transaction while preserving other fields."""
    client, default_currency = await _build_firefly_client(db)
    accounts = []
    if payload.source_name is not None or payload.destination_name is not None:
        try:
            opts = await get_finance_options(db)
            accounts = opts.accounts
        except FireflyUnavailableError:
            accounts = []

    updates: dict[str, Any] = {}
    if payload.title is not None:
        updates["description"] = payload.title.strip()
    if payload.amount is not None:
        updates["amount"] = f"{abs(float(payload.amount)):.2f}"
    if payload.category is not None:
        updates["category_name"] = payload.category.strip()
    if payload.tags is not None:
        updates["tags"] = [str(t).strip() for t in payload.tags if str(t).strip()]
    if payload.source_name is not None:
        norm_src, _ = normalize_account_name(payload.source_name, accounts)
        updates["source_name"] = norm_src
    if payload.destination_name is not None:
        norm_dst, _ = normalize_account_name(payload.destination_name, accounts)
        updates["destination_name"] = norm_dst
    if payload.tx_date is not None and payload.tx_date.strip():
        updates["date"] = payload.tx_date.strip()
    if payload.notes is not None:
        updates["notes"] = payload.notes

    updated = await client.update_transaction(tx_id, updates)
    data = updated.get("data", {})
    splits = data.get("attributes", {}).get("transactions", [])
    first = splits[0] if isinstance(splits, list) and splits else {}
    raw_tags = first.get("tags", [])
    tags_list = [str(t).strip() for t in raw_tags if str(t).strip()] if isinstance(raw_tags, list) else []
    try:
        amt = abs(float(first.get("amount", 0.0)))
    except (TypeError, ValueError):
        amt = 0.0

    return TransactionResponse(
        id=str(data.get("id") or tx_id),
        title=str(first.get("description") or payload.title or "Untitled"),
        amount=round(amt, 2),
        category=str(first.get("category_name") or "其他"),
        tx_type=str(first.get("type") or "withdrawal"),
        currency=str(first.get("currency_code") or default_currency).upper(),
        date=str(first.get("date") or "")[:10],
        source_name=str(first.get("source_name") or ""),
        destination_name=str(first.get("destination_name") or ""),
        tags=tags_list,
        notes=str(first["notes"]) if first.get("notes") is not None else None,
    )
