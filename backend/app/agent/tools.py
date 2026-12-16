"""Agent tool registry and StepOutcome dispatcher (zero direct Firefly write without HITL)."""

from dataclasses import dataclass
from typing import Any

import aiosqlite

from app.agent.diary_tools import execute_search_diary, execute_write_diary
from app.agent.habit_tools import (
    execute_create_habit,
    execute_list_habits,
    execute_log_habit,
)
from app.agent.memory import search_conversation_memory
from app.agent.notification_tools import execute_acknowledge_notification
from app.agent.profile_tools import delete_user_preference, save_user_preference
from app.agent.schedule_tools import (
    execute_complete_schedule,
    execute_create_schedule,
    execute_delete_schedule,
    execute_get_pomodoro_status,
    execute_list_schedules,
    execute_update_schedule,
)
from app.agent.tool_definitions import AGENT_TOOLS_SCHEMA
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

__all__ = ["AGENT_TOOLS_SCHEMA", "StepOutcome", "dispatch_agent_tool"]


@dataclass(slots=True)
class StepOutcome:
    """Controlled step outcome modeled after Reference Audit (Aggie agent_loop.py)."""

    data: dict[str, Any]
    next_prompt: str | None = None
    should_exit: bool = False
    draft_card: dict[str, Any] | None = None


async def dispatch_agent_tool(
    db: aiosqlite.Connection,
    tool_name: str,
    args: dict[str, Any],
    conversation_id: int | None = None,
    channel: str = "web",
) -> StepOutcome:
    """Execute a registered Agent tool and return a structured StepOutcome."""
    try:
        if tool_name == "get_finance_options":
            opts = await get_finance_options(db)
            return StepOutcome(data=opts.model_dump(), next_prompt="Finance options retrieved.")

        if tool_name == "propose_transaction":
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
            return StepOutcome(
                data={"status": "draft_created", "instruction": instruction, "draft": card},
                next_prompt=instruction,
                draft_card=card,
            )

        if tool_name == "confirm_transaction":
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
            res = await execute_create_schedule(
                db,
                kind=str(args.get("kind", "schedule")),
                title=str(args.get("title", "Untitled")),
                description=str(args.get("description", "")),
                category=str(args.get("category", "general")),
                start_at=args.get("start_at"),
                end_at=args.get("end_at"),
                remind_at=args.get("remind_at"),
            )
            return StepOutcome(data=res)

        if tool_name == "list_schedules":
            raw_inc = args.get("include_completed")
            inc_comp = bool(raw_inc) if raw_inc is not None else False
            res = await execute_list_schedules(
                db,
                start_date=args.get("start_date"),
                end_date=args.get("end_date"),
                kind=args.get("kind"),
                include_completed=inc_comp,
            )
            return StepOutcome(data=res)

        if tool_name == "update_schedule":
            res = await execute_update_schedule(
                db,
                item_id=int(args["item_id"]),
                title=args.get("title"),
                description=args.get("description"),
                start_at=args.get("start_at"),
                end_at=args.get("end_at"),
                remind_at=args.get("remind_at"),
                status=args.get("status"),
            )
            return StepOutcome(data=res)

        if tool_name == "complete_schedule":
            raw_comp = args.get("completed")
            comp_flag = True if raw_comp is None else bool(raw_comp)
            res = await execute_complete_schedule(
                db,
                item_id=int(args["item_id"]),
                completed=comp_flag,
            )
            return StepOutcome(data=res)

        if tool_name == "delete_schedule":
            res = await execute_delete_schedule(
                db,
                item_id=int(args["item_id"]),
            )
            return StepOutcome(data=res)

        if tool_name == "get_pomodoro_status":
            return StepOutcome(data=execute_get_pomodoro_status())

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

        if tool_name == "delete_user_preference":
            res = await delete_user_preference(
                db,
                fact_key=str(args.get("fact_key", "")),
            )
            return StepOutcome(data=res)

        if tool_name == "create_habit":
            res = await execute_create_habit(
                db,
                name=str(args.get("name", "")),
                target_per_day=int(args.get("target_per_day", 1) or 1),
                frequency_type=str(args.get("frequency_type", "daily") or "daily"),
                target_per_week=int(args["target_per_week"]) if args.get("target_per_week") else None,
                unit=str(args.get("unit", "次") or "次"),
                icon=str(args.get("icon", "✨") or "✨"),
                color=str(args.get("color", "#22C55E") or "#22C55E"),
                end_date=args.get("end_date"),
            )
            return StepOutcome(data=res)

        if tool_name == "list_habits":
            return StepOutcome(data=await execute_list_habits(db))

        if tool_name == "log_habit":
            res = await execute_log_habit(
                db,
                habit_name=str(args.get("habit_name", "")),
                count=int(args.get("count", 1) or 1),
                note=str(args.get("note", "")),
            )
            return StepOutcome(data=res)

        if tool_name == "write_diary":
            from app.settings.service import get_runtime_settings
            st = await get_runtime_settings(db)
            if not st.feature_diary_enabled:
                return StepOutcome(data={"error": "個人日記模組目前已停用。"})
            res = await execute_write_diary(
                db,
                content=str(args.get("content", "")),
                title=str(args.get("title", "")),
                mood=str(args.get("mood", "neutral")),
                entry_date=args.get("entry_date"),
                tags=args.get("tags"),
            )
            return StepOutcome(data=res)

        if tool_name == "search_diary":
            from app.settings.service import get_runtime_settings
            st = await get_runtime_settings(db)
            if not st.feature_diary_enabled:
                return StepOutcome(data={"error": "個人日記模組目前已停用。"})
            res = await execute_search_diary(
                db,
                query=str(args.get("query", "")),
                limit=int(args.get("limit", 5) or 5),
            )
            return StepOutcome(data=res)

        if tool_name == "acknowledge_notification":
            raw_nid = args.get("notification_id")
            nid = int(raw_nid) if raw_nid is not None else None
            res = await execute_acknowledge_notification(
                db,
                status=str(args.get("status", "done")),
                notification_id=nid,
                keyword=args.get("keyword"),
                channel="discord" if channel == "discord" else "web",
            )
            return StepOutcome(data=res)

        return StepOutcome(data={"error": f"Unknown tool: {tool_name}"})
    except (FireflyUnavailableError, FireflyValidationError, ValueError, KeyError) as exc:
        return StepOutcome(data={"error": str(exc)})
