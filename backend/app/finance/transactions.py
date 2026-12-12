"""Recent transaction listing and one-click delete service (Tier 1 Firefly expansion)."""

from datetime import date, timedelta

import aiosqlite

from app.finance.schemas import RecentTransactionItem
from app.finance.service import _build_firefly_client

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
