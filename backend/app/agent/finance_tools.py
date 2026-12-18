"""Finance HITL tool handlers extracted from agent/tools.py to keep the registry compact."""

import re
from typing import Any

import aiosqlite

from app.finance.drafts import (
    cancel_transaction_draft,
    confirm_transaction_draft,
    create_transaction_draft,
)
from app.finance.schemas import (
    TransactionDraftConfirmRequest,
    TransactionDraftCreateRequest,
    TransactionUpdateRequest,
)
from app.finance.service import get_finance_options, get_finance_summary
from app.finance.transactions import (
    list_recent_transactions,
    update_recorded_transaction,
)

_TAG_SPLIT_RE = re.compile(r"[,，、\n]+")


async def execute_get_finance_options(
    db: aiosqlite.Connection,
) -> tuple[dict[str, Any], str | None, dict[str, Any] | None]:
    """Fetch Firefly III accounts, currencies, categories, and tags."""
    opts = await get_finance_options(db)
    return opts.model_dump(), "Finance options retrieved.", None


async def execute_propose_transaction(
    db: aiosqlite.Connection,
    args: dict[str, Any],
    conversation_id: int | None = None,
) -> tuple[dict[str, Any], str | None, dict[str, Any] | None]:
    """Step 1 of HITL accounting: create a pending transaction draft card."""
    tx_type = args.get("tx_type", "withdrawal")
    raw_dest = args.get("destination_name")
    dest_name = str(raw_dest) if raw_dest is not None else ""
    raw_tags = args.get("tags")
    tags_list = (
        [str(t).strip() for t in raw_tags if str(t).strip()]
        if isinstance(raw_tags, list)
        else []
    )
    raw_currency = args.get("currency")
    currency_str = str(raw_currency).strip() if raw_currency is not None else ""
    req = TransactionDraftCreateRequest(
        title=str(args.get("title", "未命名項目")),
        amount=float(args.get("amount", 0.0)),
        currency=currency_str,
        category=str(args.get("category", "")),
        source_name=str(args.get("source_name", "Cash")),
        destination_name=dest_name,
        tx_type=tx_type,
        tags=tags_list,
        date=args.get("date"),
        conversation_id=conversation_id,
    )
    draft = await create_transaction_draft(db, req)
    card = draft.model_dump()
    instruction = (
        "互動確認卡片已顯示於 UI，請只用一句簡短回覆（跟隨使用者語言）請對方點擊卡片確認或修改，"
        "嚴禁手畫純文字卡片或重複確認。"
    )
    if not draft.is_valid:
        instruction = (
            "草稿已建立但含有白名單校驗警告（帳戶、幣別或分類不存在），"
            "請直接點出警告項目，並請使用者在網頁確認卡調整或直接回覆正確帳戶／幣別重新生成草稿。"
        )
    return {"status": "draft_created", "instruction": instruction, "draft": card}, instruction, card


async def execute_confirm_transaction(
    db: aiosqlite.Connection,
    args: dict[str, Any],
) -> tuple[dict[str, Any], str | None, dict[str, Any] | None]:
    """Step 2 of HITL accounting: commit a pending draft to Firefly III."""
    draft_id = int(args["draft_id"])
    raw_tags = args.get("tags")
    tags_override = (
        [str(t).strip() for t in raw_tags if str(t).strip()]
        if isinstance(raw_tags, list)
        else None
    )
    overrides = TransactionDraftConfirmRequest(
        title=args.get("title"),
        amount=float(args["amount"]) if args.get("amount") is not None else None,
        currency=args.get("currency"),
        source_name=args.get("source_name"),
        destination_name=args.get("destination_name"),
        category=args.get("category"),
        tags=tags_override,
        date=args.get("date"),
    )
    confirmed = await confirm_transaction_draft(db, draft_id, overrides)
    if not confirmed:
        return {"error": f"Draft {draft_id} not found."}, None, None
    return (
        {"status": "confirmed", "draft": confirmed.model_dump()},
        "Transaction confirmed and recorded in Firefly III.",
        None,
    )


async def execute_cancel_transaction_draft(
    db: aiosqlite.Connection,
    args: dict[str, Any],
) -> tuple[dict[str, Any], str | None, dict[str, Any] | None]:
    """Cancel a pending transaction draft."""
    draft_id = int(args["draft_id"])
    cancelled = await cancel_transaction_draft(db, draft_id)
    if not cancelled:
        return {"error": f"Draft {draft_id} not found."}, None, None
    return {"status": "cancelled", "draft": cancelled.model_dump()}, None, None


async def execute_query_finance(
    db: aiosqlite.Connection,
    args: dict[str, Any],
) -> tuple[dict[str, Any], str | None, dict[str, Any] | None]:
    """Query single-currency spending summary and top categories."""
    rng = "today" if args.get("range") == "today" else "month"
    summary = await get_finance_summary(db, range_type=rng, currency=args.get("currency"))
    return summary.model_dump(), None, None


def _coerce_tags_arg(raw_tags: Any) -> list[str] | None:
    """Safely convert a list or comma-separated string of tags into list[str]."""
    if raw_tags is None:
        return None
    if isinstance(raw_tags, str):
        return [t.strip() for t in _TAG_SPLIT_RE.split(raw_tags) if t.strip()]
    if isinstance(raw_tags, list):
        return [str(t).strip() for t in raw_tags if str(t).strip()]
    raise ValueError("tags must be a list of strings or a comma-separated string.")


async def execute_list_recent_transactions(
    db: aiosqlite.Connection,
    args: dict[str, Any],
) -> tuple[dict[str, Any], str | None, dict[str, Any] | None]:
    """List recent recorded Firefly III transactions with tx_id and tags."""
    raw_limit = args.get("limit", 10)
    limit = max(1, min(50, int(raw_limit) if raw_limit is not None else 10))
    items = await list_recent_transactions(db, limit=limit)
    rows = [
        {
            "tx_id": item.id,
            "date": item.date,
            "title": item.title,
            "amount": item.amount,
            "currency": item.currency,
            "tx_type": item.tx_type,
            "source_name": item.source_name,
            "destination_name": item.destination_name,
            "category": item.category,
            "tags": item.tags,
        }
        for item in items
    ]
    return {"count": len(rows), "transactions": rows}, None, None


async def execute_update_transaction(
    db: aiosqlite.Connection,
    args: dict[str, Any],
) -> tuple[dict[str, Any], str | None, dict[str, Any] | None]:
    """Update tags, category, title, amount, accounts, date, or notes of a recorded Firefly transaction."""
    tx_id = str(args.get("tx_id") or "").strip()
    if not tx_id:
        raise ValueError("tx_id is required to update a recorded transaction.")
    req = TransactionUpdateRequest(
        title=args.get("title"),
        amount=float(args["amount"]) if args.get("amount") is not None else None,
        category=args.get("category"),
        tags=_coerce_tags_arg(args.get("tags")),
        source_name=args.get("source_name"),
        destination_name=args.get("destination_name"),
        tx_date=args.get("tx_date") or args.get("date"),
        notes=args.get("notes"),
    )
    updated = await update_recorded_transaction(db, tx_id, req)
    return (
        {"status": "updated", "transaction": updated.model_dump()},
        "Recorded Firefly III transaction updated successfully.",
        None,
    )
