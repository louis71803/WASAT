"""OpenAI-compatible JSON schemas for Agent Review Goal tools."""

from typing import Any

GET_GOALS_AND_REFLECTION_ANCHOR_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "get_goals_and_reflection_anchor",
        "description": (
            "Read the user's current parent-child review goals tree together with their "
            "slow-think annual reflection workshop answers and annual companion letter. "
            "REQUIRED before calling create_review_goal or update_review_goal."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "target_year": {
                    "type": "integer",
                    "description": "Target goal year (e.g. 2027). Defaults to current year.",
                },
            },
            "required": [],
        },
    },
}

UPDATE_REVIEW_GOAL_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "update_review_goal",
        "description": (
            "Update an existing review goal's progress, status, check-in date, parent, or metadata. "
            "Requires having read get_goals_and_reflection_anchor for the goal's target_year first, "
            "and requires a non-empty anchor_rationale explaining alignment with the user's reflections."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "goal_id": {"type": "integer", "description": "ID of the review goal to update"},
                "title": {"type": "string", "description": "Optional updated goal title"},
                "parent_goal_id": {
                    "type": ["integer", "null"],
                    "description": "Optional top-level parent goal ID (null to unlink to top-level)",
                },
                "life_domain": {
                    "type": "string",
                    "enum": [
                        "career_study",
                        "finance_assets",
                        "health_energy",
                        "self_growth",
                        "relationships",
                        "lifestyle_mind",
                    ],
                },
                "goal_nature": {"type": "string", "enum": ["milestone", "habit", "exploration"]},
                "status": {"type": "string", "enum": ["active", "completed", "adjusted", "dropped"]},
                "progress_current": {"type": "integer", "minimum": 0},
                "progress_target": {"type": "integer", "minimum": 1},
                "check_in_date": {"type": "string", "description": "YYYY-MM-DD"},
                "why_note": {"type": "string"},
                "miss_reason": {
                    "type": "string",
                    "enum": ["optimistic", "priority", "external", "adjusted"],
                },
                "reflection_note": {"type": "string"},
                "anchor_rationale": {
                    "type": "string",
                    "description": "Required concise rationale referencing the user's slow-think reflection or letter.",
                },
            },
            "required": ["goal_id", "anchor_rationale"],
        },
    },
}

CREATE_REVIEW_GOAL_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "create_review_goal",
        "description": (
            "Create a new top-level North Star goal or a child action under an existing parent goal. "
            "Requires having read get_goals_and_reflection_anchor for target_year first, "
            "and requires a non-empty anchor_rationale."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "target_year": {"type": "integer", "description": "Target year (e.g. 2027)"},
                "title": {"type": "string", "description": "Goal or child action title"},
                "life_domain": {
                    "type": "string",
                    "enum": [
                        "career_study",
                        "finance_assets",
                        "health_energy",
                        "self_growth",
                        "relationships",
                        "lifestyle_mind",
                    ],
                },
                "goal_nature": {"type": "string", "enum": ["milestone", "habit", "exploration"]},
                "goal_type": {
                    "type": "string",
                    "enum": ["annual_goal", "monthly_experiment", "keep_practice"],
                },
                "parent_goal_id": {
                    "type": ["integer", "null"],
                    "description": "Optional top-level parent goal ID (omit for top-level North Star)",
                },
                "why_note": {"type": "string"},
                "check_in_date": {"type": "string", "description": "YYYY-MM-DD"},
                "progress_target": {"type": "integer", "minimum": 1},
                "anchor_rationale": {
                    "type": "string",
                    "description": "Required concise rationale referencing the user's slow-think reflection or letter.",
                },
            },
            "required": ["target_year", "title", "life_domain", "goal_nature", "anchor_rationale"],
        },
    },
}

GOAL_TOOLS_SCHEMAS: list[dict[str, Any]] = [
    GET_GOALS_AND_REFLECTION_ANCHOR_SCHEMA,
    UPDATE_REVIEW_GOAL_SCHEMA,
    CREATE_REVIEW_GOAL_SCHEMA,
]
