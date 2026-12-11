"""Agent tool registry and StepOutcome dispatcher (zero direct Firefly write without HITL)."""

from dataclasses import dataclass
from typing import Any

import aiosqlite

from app.agent.memory import search_conversation_memory
from app.agent.profile_tools import SAVE_USER_PREFERENCE_SCHEMA, save_user_preference
from app.finance.client import FireflyUnavailableError, FireflyValidationError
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
from app.scheduler.pomodoro import pomodoro_manager
from app.scheduler.schemas import ScheduleItemCreate
from app.scheduler.service import create_schedule_item, list_schedule_items


@dataclass(slots=True)
class StepOutcome:
    """Controlled step outcome modeled after Reference Audit (Aggie agent_loop.py)."""

    data: dict[str, Any]
    next_prompt: str | None = None
    should_exit: bool = False
    draft_card: dict[str, Any] | None = None


AGENT_TOOLS_SCHEMA: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_finance_options",
            "description": "Get active Firefly III asset accounts (with their currencies), enabled currencies, and categories.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_transaction",
            "description": "Step 1 of HITL accounting: create a pending transaction draft (withdrawal/deposit/transfer) for user confirmation. NEVER write directly without confirmation.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Item or expense description"},
                    "amount": {"type": "number", "description": "Transaction amount"},
                    "currency": {"type": "string", "description": "ISO currency code (e.g. TWD, EUR, USD)"},
                    "category": {"type": "string", "description": "Category name (e.g. 餐飲, 交通)"},
                    "source_name": {"type": "string", "description": "Asset account name to debit (or source for transfer)"},
                    "destination_name": {"type": "string", "description": "Merchant/expense account, or destination asset account for transfer"},
                    "tx_type": {"type": "string", "enum": ["withdrawal", "deposit", "transfer"]},
                    "date": {"type": "string", "description": "YYYY-MM-DD"},
                },
                "required": ["title", "amount"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "confirm_transaction",
            "description": "Step 2 of HITL accounting: confirm a pending transaction draft (with optional user overrides) and commit it to Firefly III.",
            "parameters": {
                "type": "object",
                "properties": {
                    "draft_id": {"type": "integer", "description": "ID of the pending draft"},
                    "title": {"type": "string"},
                    "amount": {"type": "number"},
                    "currency": {"type": "string"},
                    "source_name": {"type": "string"},
                    "destination_name": {"type": "string"},
                    "category": {"type": "string"},
                    "date": {"type": "string"},
                },
                "required": ["draft_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "cancel_transaction_draft",
            "description": "Cancel a pending transaction draft.",
            "parameters": {
                "type": "object",
                "properties": {"draft_id": {"type": "integer"}},
                "required": ["draft_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_finance",
            "description": "Query spending summary and top categories for a single currency (never mixes currencies).",
            "parameters": {
                "type": "object",
                "properties": {
                    "range": {"type": "string", "enum": ["today", "month"]},
                    "currency": {"type": "string", "description": "Currency code such as TWD, EUR, USD"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_schedule",
            "description": "Create a schedule event, todo item, or reminder.",
            "parameters": {
                "type": "object",
                "properties": {
                    "kind": {"type": "string", "enum": ["schedule", "todo", "reminder"]},
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "category": {"type": "string"},
                    "start_at": {"type": "string", "description": "ISO datetime YYYY-MM-DDTHH:MM:SS"},
                    "end_at": {"type": "string", "description": "ISO datetime YYYY-MM-DDTHH:MM:SS"},
                    "remind_at": {"type": "string", "description": "ISO datetime for reminder trigger"},
                },
                "required": ["title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_schedules",
            "description": "List existing schedules, todos, or reminders.",
            "parameters": {
                "type": "object",
                "properties": {
                    "kind": {"type": "string", "enum": ["schedule", "todo", "reminder"]},
                    "status": {"type": "string", "enum": ["pending", "done", "cancelled"]},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "start_pomodoro",
            "description": "Start a Pomodoro focus timer session.",
            "parameters": {
                "type": "object",
                "properties": {
                    "task_title": {"type": "string"},
                    "duration_sec": {"type": "integer", "description": "Duration in seconds (default 1500)"},
                },
                "required": ["task_title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_memory",
            "description": "Search past conversations for keywords or facts.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        },
    },
    SAVE_USER_PREFERENCE_SCHEMA,
]


async def dispatch_agent_tool(
    db: aiosqlite.Connection,
    tool_name: str,
    args: dict[str, Any],
    conversation_id: int | None = None,
) -> StepOutcome:
    """Execute a registered Agent tool and return a structured StepOutcome."""
    try:
        if tool_name == "get_finance_options":
            opts = await get_finance_options(db)
            return StepOutcome(data=opts.model_dump(), next_prompt="Finance options retrieved.")

        if tool_name == "propose_transaction":
            req = TransactionDraftCreateRequest(
                title=str(args.get("title", "未命名項目")),
                amount=float(args.get("amount", 0.0)),
                currency=str(args.get("currency", "TWD")),
                category=str(args.get("category", "其他")),
                source_name=str(args.get("source_name", "Cash")),
                destination_name=str(args.get("destination_name", "Expense")),
                tx_type=args.get("tx_type", "withdrawal"),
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
                    "草稿已建立但含有白名單校驗警告（帳戶或幣別不存在），"
                    "請直接點出警告項目並請使用者在互動卡片下拉選單修正後再確認。"
                )
            return StepOutcome(
                data={"status": "draft_created", "instruction": instruction, "draft": card},
                next_prompt=instruction,
                draft_card=card,
            )

        if tool_name == "confirm_transaction":
            draft_id = int(args["draft_id"])
            overrides = TransactionDraftConfirmRequest(
                title=args.get("title"),
                amount=float(args["amount"]) if args.get("amount") is not None else None,
                currency=args.get("currency"),
                source_name=args.get("source_name"),
                destination_name=args.get("destination_name"),
                category=args.get("category"),
                date=args.get("date"),
            )
            confirmed = await confirm_transaction_draft(db, draft_id, overrides)
            if not confirmed:
                return StepOutcome(data={"error": f"Draft {draft_id} not found."})
            return StepOutcome(
                data={"status": "confirmed", "draft": confirmed.model_dump()},
                next_prompt="Transaction confirmed and recorded in Firefly III.",
            )

        if tool_name == "cancel_transaction_draft":
            draft_id = int(args["draft_id"])
            cancelled = await cancel_transaction_draft(db, draft_id)
            if not cancelled:
                return StepOutcome(data={"error": f"Draft {draft_id} not found."})
            return StepOutcome(data={"status": "cancelled", "draft": cancelled.model_dump()})

        if tool_name == "query_finance":
            rng = "today" if args.get("range") == "today" else "month"
            summary = await get_finance_summary(db, range_type=rng, currency=args.get("currency"))
            return StepOutcome(data=summary.model_dump())

        if tool_name == "create_schedule":
            item_req = ScheduleItemCreate(
                kind=args.get("kind", "schedule"),
                title=str(args.get("title", "Untitled")),
                description=str(args.get("description", "")),
                category=str(args.get("category", "general")),
                start_at=args.get("start_at"),
                end_at=args.get("end_at"),
                remind_at=args.get("remind_at"),
            )
            return StepOutcome(data=(await create_schedule_item(db, item_req)).model_dump())

        if tool_name == "list_schedules":
            items = await list_schedule_items(db, kind=args.get("kind"), status=args.get("status"))
            return StepOutcome(data={"items": [i.model_dump() for i in items]})

        if tool_name == "start_pomodoro":
            pomo = await pomodoro_manager.start(
                task_title=str(args.get("task_title", "Focus Session")),
                duration_sec=int(args.get("duration_sec", 1500)),
                db=db,
            )
            return StepOutcome(data=pomo.model_dump())

        if tool_name == "search_memory":
            hits = await search_conversation_memory(db, query=str(args.get("query", "")))
            return StepOutcome(data={"hits": [h.model_dump() for h in hits]})

        if tool_name == "save_user_preference":
            res = await save_user_preference(
                db,
                category=str(args.get("category", "preference")),
                fact_key=str(args.get("fact_key", "")),
                fact_value=str(args.get("fact_value", "")),
            )
            return StepOutcome(data=res)

        return StepOutcome(data={"error": f"Unknown tool: {tool_name}"})
    except (FireflyUnavailableError, FireflyValidationError, ValueError, KeyError) as exc:
        return StepOutcome(data={"error": str(exc)})
