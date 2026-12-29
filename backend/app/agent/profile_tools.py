"""L1 user preference write and delete tools enforcing Action-Verified and anti-pollution rules."""

from typing import Any

import aiosqlite

from app.agent.memory import (
    delete_profile_fact_by_key,
    list_profile_facts,
    upsert_profile_fact,
)
from app.agent.schemas import ProfileFactUpsertRequest
from app.core.l1_hygiene import collect_persona_tokens, detect_persona_specific_l1_fact

SAVE_USER_PREFERENCE_SCHEMA: dict[str, object] = {
    "type": "function",
    "function": {
        "name": "save_user_preference",
        "description": (
            "Save an explicit, lasting user preference or accounting/scheduling rule into L1 memory "
            "(preserves previous_value history). Only store persona-agnostic real-life rules/facts/preferences; "
            "NEVER store character-specific roleplay gags or single-persona banter."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "description": "Category such as finance, schedule, habit, or preference",
                },
                "fact_key": {
                    "type": "string",
                    "description": "Short stable key, e.g. default_food_account",
                },
                "fact_value": {
                    "type": "string",
                    "description": "Concise verified rule or preference value",
                },
            },
            "required": ["fact_key", "fact_value"],
        },
    },
}

DELETE_USER_PREFERENCE_SCHEMA: dict[str, object] = {
    "type": "function",
    "function": {
        "name": "delete_user_preference",
        "description": (
            "Delete a specific L1 user preference or profile fact by exact fact_key when the user asks to forget "
            "or clean up an outdated/wrong rule. Never guesses or fuzzy-deletes other facts."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "fact_key": {
                    "type": "string",
                    "description": "Exact fact_key to delete",
                },
            },
            "required": ["fact_key"],
        },
    },
}


async def _resolve_target_persona_id(db: aiosqlite.Connection, matched_pid: int | None) -> int:
    if matched_pid is not None:
        return matched_pid
    row = await (
        await db.execute("SELECT id FROM personas WHERE is_active = 1 ORDER BY id ASC LIMIT 1")
    ).fetchone()
    if row:
        return int(row["id"])
    fallback = await (await db.execute("SELECT id FROM personas ORDER BY id ASC LIMIT 1")).fetchone()
    return int(fallback["id"]) if fallback else 1


async def save_user_preference(
    db: aiosqlite.Connection,
    *,
    category: str = "preference",
    fact_key: str,
    fact_value: str,
    source_message_id: int | None = None,
) -> dict[str, object]:
    """Validate and persist a persona-agnostic L1 preference, redirecting roleplay gags to persona policies."""
    clean_cat = category.strip() or "preference"
    clean_key = fact_key.strip()
    clean_val = fact_value.strip()
    if not clean_key or not clean_val:
        return {"error": "Both fact_key and fact_value must be non-empty."}

    personas = await collect_persona_tokens(db)
    is_persona_specific, matched_pid = detect_persona_specific_l1_fact(
        clean_key, clean_val, personas, category=clean_cat
    )
    if is_persona_specific:
        target_pid = await _resolve_target_persona_id(db, matched_pid)
        await db.execute(
            """
            INSERT INTO relationship_policies (
                persona_id, policy_key, category, instruction,
                source, confidence, active, updated_at
            )
            VALUES (?, ?, 'banter', ?, 'user_explicit', 1.0, 1, datetime('now'))
            ON CONFLICT(persona_id, policy_key) DO UPDATE SET
                instruction = excluded.instruction,
                source = 'user_explicit',
                confidence = 1.0,
                active = 1,
                updated_at = datetime('now')
            """,
            (target_pid, clean_key[:120], clean_val[:200]),
        )
        await db.commit()
        return {
            "status": "redirected_to_persona_policy",
            "persona_id": target_pid,
            "policy_key": clean_key[:120],
            "message": "已改存為目前夥伴的專屬相處默契，避免影響其他夥伴。",
        }

    saved = await upsert_profile_fact(
        db,
        ProfileFactUpsertRequest(
            category=clean_cat,
            fact_key=clean_key,
            fact_value=clean_val,
            source_message_id=source_message_id,
        ),
    )
    return {
        "status": "saved",
        "fact": saved.model_dump(),
    }


async def execute_save_user_preference(
    db: aiosqlite.Connection,
    args: dict[str, Any],
    source_message_id: int | None = None,
) -> dict[str, object]:
    """Dict-argument wrapper around save_user_preference for tool dispatchers and tests."""
    return await save_user_preference(
        db,
        category=str(args.get("category", "preference")),
        fact_key=str(args.get("fact_key", "")),
        fact_value=str(args.get("fact_value", "")),
        source_message_id=source_message_id,
    )


async def delete_user_preference(
    db: aiosqlite.Connection,
    *,
    fact_key: str,
) -> dict[str, object]:
    """Delete an L1 user preference strictly by exact fact_key; list available keys if missing."""
    clean_key = fact_key.strip()
    if not clean_key:
        facts = await list_profile_facts(db)
        return {
            "status": "not_found",
            "message": "fact_key cannot be empty.",
            "available_fact_keys": [f.fact_key for f in facts],
        }

    deleted = await delete_profile_fact_by_key(db, clean_key)
    if not deleted:
        facts = await list_profile_facts(db)
        return {
            "status": "not_found",
            "message": f"No L1 preference found with exact fact_key '{clean_key}'.",
            "available_fact_keys": [f.fact_key for f in facts],
        }
    return {
        "status": "deleted",
        "fact_key": clean_key,
    }
