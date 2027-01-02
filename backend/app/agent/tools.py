"""Agent tool registry and StepOutcome dispatcher (zero direct Firefly write without HITL)."""

import json
from dataclasses import dataclass
from typing import Any

import aiosqlite

from app.agent.attachment_tools import (
    execute_list_attachments,
    execute_pin_attachment,
    execute_send_attachment,
)
from app.agent.diary_tools import execute_search_diary, execute_write_diary
from app.agent.finance_tools import (
    execute_cancel_transaction_draft,
    execute_confirm_transaction,
    execute_get_finance_options,
    execute_list_recent_transactions,
    execute_propose_transaction,
    execute_query_finance,
    execute_update_transaction,
)
from app.agent.forget_tools import (
    execute_execute_forget_plan,
    execute_plan_forget_memory,
)
from app.agent.goal_tools import TurnGoalGuardState, dispatch_goal_tool
from app.agent.habit_tools import (
    execute_create_habit,
    execute_get_habit_history,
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
from app.agent.sticker_hook import execute_send_sticker
from app.agent.tool_definitions import AGENT_TOOLS_SCHEMA
from app.agent.web_tools import (
    TurnWebSecurityState,
    execute_read_webpage,
    execute_web_search,
)
from app.finance.client import (
    FireflyNotFoundError,
    FireflyUnavailableError,
    FireflyValidationError,
)
from app.scheduler.pomodoro import pomodoro_manager
from app.web_radar.config import increment_firewall_blocked_count

__all__ = ["AGENT_TOOLS_SCHEMA", "StepOutcome", "dispatch_agent_tool"]


@dataclass(slots=True)
class StepOutcome:
    """Controlled step outcome modeled after Reference Audit (Aggie agent_loop.py)."""

    data: dict[str, Any]
    next_prompt: str | None = None
    should_exit: bool = False
    draft_card: dict[str, Any] | None = None


async def _dispatch_finance(
    db: aiosqlite.Connection, tool_name: str, args: dict[str, Any], conversation_id: int | None
) -> StepOutcome | None:
    if tool_name == "get_finance_options":
        data, prompt, card = await execute_get_finance_options(db)
    elif tool_name == "propose_transaction":
        data, prompt, card = await execute_propose_transaction(db, args, conversation_id)
    elif tool_name == "confirm_transaction":
        data, prompt, card = await execute_confirm_transaction(db, args)
    elif tool_name == "cancel_transaction_draft":
        data, prompt, card = await execute_cancel_transaction_draft(db, args)
    elif tool_name == "query_finance":
        data, prompt, card = await execute_query_finance(db, args)
    elif tool_name == "list_recent_transactions":
        data, prompt, card = await execute_list_recent_transactions(db, args)
    elif tool_name == "update_transaction":
        data, prompt, card = await execute_update_transaction(db, args)
    else:
        return None
    return StepOutcome(data=data, next_prompt=prompt, draft_card=card)


async def _dispatch_habit(
    db: aiosqlite.Connection, tool_name: str, args: dict[str, Any], channel: str
) -> StepOutcome | None:
    if tool_name not in ("create_habit", "list_habits", "log_habit", "get_habit_history"):
        return None
    from app.settings.service import get_runtime_settings

    if not (await get_runtime_settings(db)).feature_habits_enabled:
        return StepOutcome(data={"error": "習慣追蹤模組目前已停用。"})
    if tool_name == "create_habit":
        return StepOutcome(data=await execute_create_habit(
            db, name=str(args.get("name", "")), target_per_day=int(args.get("target_per_day", 1) or 1),
            frequency_type=str(args.get("frequency_type", "daily") or "daily"),
            target_per_week=int(args["target_per_week"]) if args.get("target_per_week") else None,
            unit=str(args.get("unit", "次") or "次"), icon=str(args.get("icon", "✨") or "✨"),
            color=str(args.get("color", "#22C55E") or "#22C55E"), end_date=args.get("end_date"),
            log_schema_hint=str(args.get("log_schema_hint", "general") or "general"),
            total_target=float(args["total_target"]) if args.get("total_target") is not None else None,
            initial_progress=float(args.get("initial_progress", 0) or 0),
        ))
    if tool_name == "list_habits":
        return StepOutcome(data=await execute_list_habits(db))
    if tool_name == "get_habit_history":
        return StepOutcome(data=await execute_get_habit_history(
            db, habit_name=str(args.get("habit_name", "")),
            days=int(args.get("days", 14) or 14), keyword=args.get("keyword"),
            limit=int(args.get("limit", 10) or 10),
        ))
    raw_amt, raw_prog, raw_cnt = args.get("amount"), args.get("progress_to"), args.get("count")
    return StepOutcome(data=await execute_log_habit(
        db, habit_name=str(args.get("habit_name", "")),
        count=int(raw_cnt) if raw_cnt is not None else None,
        amount=float(raw_amt) if raw_amt is not None else None,
        progress_to=float(raw_prog) if raw_prog is not None else None,
        note=str(args.get("note", "")), summary=str(args.get("summary", "")),
        content_md=str(args.get("content_md", "")),
        metrics=args.get("metrics") if isinstance(args.get("metrics"), dict) else None,
        tags=args.get("tags") if isinstance(args.get("tags"), list) else None,
        source="discord" if channel == "discord" else "chat",
    ))


async def dispatch_agent_tool(
    db: aiosqlite.Connection,
    tool_name: str,
    args: dict[str, Any],
    conversation_id: int | None = None,
    channel: str = "web",
    user_message: str | None = None,
    web_security: TurnWebSecurityState | None = None,
    goal_guard: TurnGoalGuardState | None = None,
) -> StepOutcome:
    """Execute a registered Agent tool and return a structured StepOutcome."""
    try:
        if web_security is not None:
            blocked_json = web_security.check_before_dispatch(tool_name, args)
            if blocked_json is not None:
                await increment_firewall_blocked_count(db, 1)
                return StepOutcome(data=dict(json.loads(blocked_json)))

        if tool_name == "web_search":
            res = await execute_web_search(db, args, web_security=web_security)
            if web_security is not None:
                web_security.record_after_dispatch(tool_name)
            return StepOutcome(data=res)
        if tool_name == "read_webpage":
            res = await execute_read_webpage(db, args, web_security=web_security)
            if web_security is not None:
                web_security.record_after_dispatch(tool_name)
            return StepOutcome(data=res)

        fin = await _dispatch_finance(db, tool_name, args, conversation_id)
        if fin is not None:
            return fin

        if tool_name == "create_schedule":
            return StepOutcome(data=await execute_create_schedule(
                db, kind=str(args.get("kind", "schedule")), title=str(args.get("title", "Untitled")),
                description=str(args.get("description", "")), category=str(args.get("category", "general")),
                start_at=args.get("start_at"), end_at=args.get("end_at"), remind_at=args.get("remind_at"),
            ))
        if tool_name == "list_schedules":
            raw_inc = args.get("include_completed")
            return StepOutcome(data=await execute_list_schedules(
                db, start_date=args.get("start_date"), end_date=args.get("end_date"),
                kind=args.get("kind"), include_completed=bool(raw_inc) if raw_inc is not None else False,
            ))
        if tool_name == "update_schedule":
            return StepOutcome(data=await execute_update_schedule(
                db, item_id=int(args["item_id"]), title=args.get("title"), description=args.get("description"),
                start_at=args.get("start_at"), end_at=args.get("end_at"),
                remind_at=args.get("remind_at"), status=args.get("status"),
            ))
        if tool_name == "complete_schedule":
            raw_comp = args.get("completed")
            return StepOutcome(data=await execute_complete_schedule(
                db, item_id=int(args["item_id"]), completed=True if raw_comp is None else bool(raw_comp),
            ))
        if tool_name == "delete_schedule":
            return StepOutcome(data=await execute_delete_schedule(db, item_id=int(args["item_id"])))
        if tool_name == "get_pomodoro_status":
            return StepOutcome(data=execute_get_pomodoro_status())
        if tool_name == "start_pomodoro":
            pomo = await pomodoro_manager.start(
                task_title=str(args.get("task_title", "Focus Session")),
                duration_sec=int(args.get("duration_sec", 1500)), db=db,
            )
            return StepOutcome(data=pomo.model_dump())
        if tool_name == "search_memory":
            hits = await search_conversation_memory(db, query=str(args.get("query", "")))
            return StepOutcome(data={"hits": [h.model_dump() for h in hits]})
        if tool_name == "save_user_preference":
            return StepOutcome(data=await save_user_preference(
                db, category=str(args.get("category", "preference")),
                fact_key=str(args.get("fact_key", "")), fact_value=str(args.get("fact_value", "")),
            ))
        if tool_name == "delete_user_preference":
            return StepOutcome(data=await delete_user_preference(db, fact_key=str(args.get("fact_key", ""))))
        hab = await _dispatch_habit(db, tool_name, args, channel)
        if hab is not None:
            return hab
        goal_res = await dispatch_goal_tool(
            db, tool_name, args, conversation_id=conversation_id, goal_guard=goal_guard
        )
        if goal_res is not None:
            return StepOutcome(data=goal_res)
        if tool_name in ("write_diary", "search_diary"):
            from app.settings.service import get_runtime_settings

            if not (await get_runtime_settings(db)).feature_diary_enabled:
                return StepOutcome(data={"error": "個人日記模組目前已停用。"})
            if tool_name == "write_diary":
                return StepOutcome(data=await execute_write_diary(
                    db, content=str(args.get("content", "")), title=str(args.get("title", "")),
                    mood=str(args.get("mood", "neutral")), entry_date=args.get("entry_date"), tags=args.get("tags"),
                ))
            return StepOutcome(data=await execute_search_diary(
                db, query=str(args.get("query", "")), limit=int(args.get("limit", 5) or 5),
            ))
        if tool_name == "acknowledge_notification":
            raw_nid = args.get("notification_id")
            return StepOutcome(data=await execute_acknowledge_notification(
                db, status=str(args.get("status", "done")),
                notification_id=int(raw_nid) if raw_nid is not None else None,
                keyword=args.get("keyword"), channel="discord" if channel == "discord" else "web",
            ))
        if tool_name == "plan_forget_memory":
            return StepOutcome(data=await execute_plan_forget_memory(
                db, topic=str(args.get("topic", "")), keywords=args.get("keywords"),
            ))
        if tool_name == "execute_forget_plan":
            return StepOutcome(data=await execute_execute_forget_plan(
                db, plan_token=str(args.get("plan_token", "")),
                user_explicitly_confirmed=bool(args.get("user_explicitly_confirmed", False)),
                user_message=user_message,
            ))
        if tool_name == "pin_attachment":
            raw_aid = args.get("attachment_id")
            raw_pin = args.get("pinned")
            return StepOutcome(data=await execute_pin_attachment(
                db, conversation_id=conversation_id,
                attachment_id=int(raw_aid) if raw_aid is not None else None,
                filename_keyword=args.get("filename_keyword"),
                pinned=True if raw_pin is None else bool(raw_pin),
                reason=args.get("reason"), file_category=args.get("file_category"),
            ))
        if tool_name == "list_attachments":
            return StepOutcome(data=await execute_list_attachments(
                db, category=args.get("category"),
                pinned_only=bool(args.get("pinned_only", False)),
                limit=int(args.get("limit", 10) or 10),
            ))
        if tool_name == "send_attachment":
            return StepOutcome(data=await execute_send_attachment(db, args))
        if tool_name == "send_sticker":
            return StepOutcome(data=await execute_send_sticker(db, args))

        return StepOutcome(data={"error": f"Unknown tool: {tool_name}"})
    except (FireflyNotFoundError, FireflyUnavailableError, FireflyValidationError, ValueError, KeyError) as exc:
        return StepOutcome(data={"error": str(exc)})
