"""Finance HITL tool handlers extracted from agent/tools.py to keep the registry compact."""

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
)
from app.finance.service import get_finance_options, get_finance_summary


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
