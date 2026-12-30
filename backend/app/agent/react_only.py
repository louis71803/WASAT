"""Agent-layer guardrails for Discord react-only lightweight emoji responses (5 zero-cost hard locks)."""

from __future__ import annotations

import re

import aiosqlite

from app.agent.tool_selector import collect_active_state_locks
from app.decision.react_gate import ReactOnlyVerdict, decide_react_only

MAX_REACT_ONLY_CHARS = 18
_BLOCKING_LOCK_HINTS: frozenset[str] = frozenset({
    "pending_transaction_draft",
    "pending_forget_plan",
    "pending_notifications",
})
_BLOCKING_PATTERN = re.compile(r"[?？\d]|記|幫|查|刪|改|排|提醒|番茄|忘|帳|元|塊")


async def _is_react_only_enabled(db: aiosqlite.Connection) -> bool:
    """Read discord_react_only_enabled from app_settings (defaults to True)."""
    try:
        row = await (
            await db.execute("SELECT value FROM app_settings WHERE key = 'discord_react_only_enabled'")
        ).fetchone()
        if row is not None:
            return str(row["value"]).strip().lower() not in ("0", "false", "no", "off")
    except aiosqlite.Error:
        pass
    return True


async def _load_recent_context_snippet(db: aiosqlite.Connection, conversation_id: int) -> str:
    """Load the latest 2 user/assistant messages as compact context for react-only evaluation."""
    rows = await (
        await db.execute(
            """
            SELECT role, content FROM messages
            WHERE conversation_id = ? AND role IN ('user', 'assistant')
            ORDER BY id DESC LIMIT 2
            """,
            (conversation_id,),
        )
    ).fetchall()
    lines: list[str] = []
    for row in reversed(rows):
        txt = str(row["content"] or "").replace("\n", " ").strip()
        if txt:
            prefix = "U" if str(row["role"]) == "user" else "A"
            lines.append(f"{prefix}: {txt[:100]}")
    return "\n".join(lines)


async def evaluate_discord_react_only(
    db: aiosqlite.Connection,
    *,
    conversation_id: int,
    user_text: str,
    has_attachments: bool = False,
    has_reply_prefix: bool = False,
) -> ReactOnlyVerdict:
    """Run 5 <1ms hard safety locks before delegating short Discord turns to decide_react_only."""
    deny = ReactOnlyVerdict(react_only=False, emoji="", confidence=0.0, source="heuristic", latency_ms=0)

    # Lock 1: Feature switch must be enabled
    if not await _is_react_only_enabled(db):
        return deny

    # Lock 2: Any attachment or quoted reply prefix requires full Agent reasoning
    if has_attachments or has_reply_prefix:
        return deny

    # Lock 3: Empty or overly long messages cannot be pure closing reactions
    cleaned = " ".join((user_text or "").split()).strip()
    if not cleaned or len(cleaned) > MAX_REACT_ONLY_CHARS:
        return deny

    # Lock 4: Questions, numbers, or action keywords always route to Agent
    if _BLOCKING_PATTERN.search(cleaned):
        return deny

    # Lock 5: Active pending transaction drafts, forget plans, or recent pending notifications block react_only
    _, lock_hints = await collect_active_state_locks(db, conversation_id, history=[], bound_attachments=[])
    if any(hint in _BLOCKING_LOCK_HINTS for hint in lock_hints):
        return deny

    recent_context = await _load_recent_context_snippet(db, conversation_id)
    return await decide_react_only(db, user_text=cleaned, recent_context=recent_context)


__all__ = ["MAX_REACT_ONLY_CHARS", "evaluate_discord_react_only"]
