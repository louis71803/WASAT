"""L1 user preference write tool enforcing Action-Verified principle and history tracking."""

import aiosqlite

from app.agent.memory import upsert_profile_fact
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
