"""Agent tool schemas and handlers for two-stage safe memory forgetting (Forget != Delete)."""

from typing import Any

import aiosqlite

from app.agent.forget_service import execute_forget_plan, plan_forget_memory
from app.decision.service import (
    FORGET_GATE_MIN_CONFIDENCE,
    decide_forget_consent,
)

PLAN_FORGET_MEMORY_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "plan_forget_memory",
        "description": (
            "Stage 1 (READ-ONLY) of Safe Forget: scan all memory layers for a topic/keywords without deleting anything, "
            "create a 10-minute plan_token, and return affected counts plus uncleanable places. "
            "After calling this, you MUST clearly explain the affected scope, irreversible effects, "
            "and uncleanable raw chats/diaries to the user and wait for explicit full confirmation."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "topic": {
                    "type": "string",
                    "description": "Topic, person name, or phrase the user wants to forget",
                },
                "keywords": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional related aliases or keywords to include in the scan",
                },
            },
            "required": ["topic"],
        },
    },
}

EXECUTE_FORGET_PLAN_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "execute_forget_plan",
        "description": (
            "Stage 2 of Safe Forget: execute a pending forget plan_token, write an irreversible hash tombstone, "
            "and verify cleanup. CRITICAL RULE: ONLY call this after the user has explicitly and completely confirmed "
            "the Stage 1 plan. Silence, ambiguity, or partial consent MUST NEVER trigger this tool. "
            "In your final reply, NEVER repeat or quote the forgotten sensitive plaintext."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "plan_token": {
                    "type": "string",
                    "description": "The exact plan_token returned by plan_forget_memory",
                },
                "user_explicitly_confirmed": {
                    "type": "boolean",
                    "description": "Must be true ONLY when the user explicitly confirmed the entire forget plan.",
                },
            },
            "required": ["plan_token", "user_explicitly_confirmed"],
        },
    },
}


async def execute_plan_forget_memory(
    db: aiosqlite.Connection,
    topic: str,
    keywords: list[str] | None = None,
) -> dict[str, Any]:
    """Run Stage 1 read-only forget inventory and return instructions for the model."""
    clean_kw = [str(k).strip() for k in keywords if str(k).strip()] if isinstance(keywords, list) else None
    plan = await plan_forget_memory(db, topic=topic, keywords=clean_kw)
    return {
        **plan,
        "next_instruction": (
            "請將上述影響筆數（事實／人物／策略／向量／簡報）、不可逆警告、以及「清不掉的地方（主對話與手寫日記原文）」"
            "完整說明給使用者，並明確告知將寫入防寫回墓碑。等待使用者明確完整確認後，才可呼叫 execute_forget_plan；"
            "沉默、含糊或只同意一半絕不可執行。"
        ),
    }


async def execute_execute_forget_plan(
    db: aiosqlite.Connection,
    plan_token: str,
    user_explicitly_confirmed: bool,
    *,
    user_message: str | None = None,
) -> dict[str, Any]:
    """Run Stage 2 forget execution with optional Gate 2 objective consent verification."""
    if bool(user_explicitly_confirmed) and user_message is not None:
        plan_row = await (
            await db.execute(
                "SELECT scope_summary, status FROM forget_plans WHERE plan_token = ?",
                (plan_token.strip(),),
            )
        ).fetchone()
        if plan_row is not None and str(plan_row["status"]) == "pending":
            verdict = await decide_forget_consent(
                db,
                user_message=user_message,
                scope_summary=str(plan_row["scope_summary"] or ""),
            )
            if not verdict.used_fallback and (
                not verdict.is_unambiguous_consent or verdict.confidence < FORGET_GATE_MIN_CONFIDENCE
            ):
                return {
                    "plan_token": plan_token,
                    "status": "rejected_by_decision_guard",
                    "cleaned_verified": False,
                    "tombstone_written": False,
                    "deleted_counts": {
                        "facts": 0,
                        "people": 0,
                        "policies": 0,
                        "embeddings": 0,
                        "briefs": 0,
                    },
                    "message": (
                        "安全遺忘客觀確認鎖攔截：使用者本輪回覆尚未構成明確無歧義的永久遺忘同意"
                        f"（信心度 {verdict.confidence:.2f} < {FORGET_GATE_MIN_CONFIDENCE:.2f}）。"
                        "原遺忘計畫代碼仍保留有效，請再次向使用者取得明確完整確認後再執行。"
                    ),
                    "decision_reason": verdict.reason,
                    "reply_guardrail": (
                        "回覆使用者時嚴禁複述被遺忘的敏感原文；請溫和再次向使用者確認是否確定永久遺忘。"
                    ),
                }

    result = await execute_forget_plan(
        db,
        plan_token=plan_token,
        confirmed=bool(user_explicitly_confirmed),
    )
    return {
        **result,
        "reply_guardrail": (
            "回覆使用者時嚴禁複述被遺忘的敏感原文；僅誠實回報是否已完成撤銷與檢索驗證。"
        ),
    }
