"""L1 user preference write and delete tools enforcing Action-Verified and anti-pollution rules."""

import aiosqlite

from app.agent.memory import (
    delete_profile_fact_by_key,
    list_profile_facts,
    upsert_profile_fact,
)
from app.agent.schemas import ProfileFactUpsertRequest

SAVE_USER_PREFERENCE_SCHEMA: dict[str, object] = {
    "type": "function",
    "function": {
        "name": "save_user_preference",
        "description": (
            "Save an explicit, lasting user preference or accounting/scheduling rule into L1 memory "
            "(preserves previous_value history). Only call when the user explicitly states a rule or preference."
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


async def save_user_preference(
    db: aiosqlite.Connection,
    *,
    category: str = "preference",
    fact_key: str,
    fact_value: str,
    source_message_id: int | None = None,
) -> dict[str, object]:
    """Validate and persist a user preference fact into user_profile_facts."""
    clean_key = fact_key.strip()
    clean_val = fact_value.strip()
    if not clean_key or not clean_val:
        return {"error": "Both fact_key and fact_value must be non-empty."}

    saved = await upsert_profile_fact(
        db,
        ProfileFactUpsertRequest(
            category=category.strip() or "preference",
            fact_key=clean_key,
            fact_value=clean_val,
            source_message_id=source_message_id,
        ),
    )
    return {
        "status": "saved",
        "fact": saved.model_dump(),
    }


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
