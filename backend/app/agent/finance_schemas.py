"""Finance HITL tool schemas extracted from tool_definitions.py to keep registry compact."""

from typing import Any

FINANCE_TOOLS_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_finance_options",
            "description": "Get active Firefly III asset accounts (with currencies), enabled currencies, and categories.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_transaction",
            "description": "Step 1 of HITL: create a pending transaction draft for confirmation. Never write directly. Call once per expense item if the user logs multiple items.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Expense description"},
                    "amount": {"type": "number", "description": "Transaction amount"},
                    "currency": {
                        "type": "string",
                        "description": 'Optional ISO code (e.g. TWD, EUR, USD). Leave empty ("") when the user did not specify a currency so the system automatically inherits the source asset account\'s currency.',
                    },
                    "category": {"type": "string", "description": "Category name"},
                    "source_name": {"type": "string", "description": "Source asset account name"},
                    "destination_name": {"type": "string", "description": "Destination account"},
                    "tx_type": {"type": "string", "enum": ["withdrawal", "deposit", "transfer"]},
                    "tags": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Optional tag names from available tags list",
                    },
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
            "description": "Step 2 of HITL: confirm a pending transaction draft and commit to Firefly III.",
            "parameters": {
                "type": "object",
                "properties": {
                    "draft_id": {"type": "integer", "description": "ID of the draft"},
                    "title": {"type": "string"},
                    "amount": {"type": "number"},
                    "currency": {"type": "string"},
                    "source_name": {"type": "string"},
                    "destination_name": {"type": "string"},
                    "category": {"type": "string"},
                    "tags": {"type": "array", "items": {"type": "string"}},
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
            "description": "Query spending summary and top categories for a single currency.",
            "parameters": {
                "type": "object",
                "properties": {
                    "range": {"type": "string", "enum": ["today", "month"]},
                    "currency": {"type": "string", "description": "Currency code like TWD, EUR"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_recent_transactions",
            "description": "List recently recorded Firefly III transactions (with tx_id, date, title, amount, currency, source_name, category, tags). Call this first to find the exact tx_id when the user wants to inspect or edit a previously recorded transaction.",
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Number of recent transactions to fetch (1-50, default 10)",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_transaction",
            "description": "Directly update an already recorded Firefly III transaction by tx_id (e.g., add/change tags like ['Needs'], update category, title, amount, accounts, date, or notes). Unspecified fields are preserved intact.",
            "parameters": {
                "type": "object",
                "properties": {
                    "tx_id": {"type": "string", "description": "Firefly III transaction ID from list_recent_transactions"},
                    "tags": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Complete replacement tag list for the transaction, e.g. ['Needs']",
                    },
                    "category": {"type": "string", "description": "Updated category name"},
                    "title": {"type": "string", "description": "Updated transaction description/title"},
                    "amount": {"type": "number", "description": "Updated positive amount"},
                    "source_name": {"type": "string", "description": "Updated source account name"},
                    "destination_name": {"type": "string", "description": "Updated destination account name"},
                    "tx_date": {"type": "string", "description": "Updated date YYYY-MM-DD"},
                    "notes": {"type": "string", "description": "Updated transaction notes"},
                },
                "required": ["tx_id"],
            },
        },
    },
]
