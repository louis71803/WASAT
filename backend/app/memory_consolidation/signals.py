"""Helpers for reading and consuming implicit interaction signals (e.g. Discord reactions)."""

from typing import Any

import aiosqlite


async def count_unprocessed_signals(db: aiosqlite.Connection) -> int:
    """Return total number of unprocessed interaction_signals."""
    row = await (
        await db.execute("SELECT COUNT(*) AS cnt FROM interaction_signals WHERE processed = 0")
    ).fetchone()
    return int(row["cnt"]) if row else 0


async def fetch_unprocessed_signals(
    db: aiosqlite.Connection,
    *,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """Load oldest unprocessed interaction_signals for the current consolidation batch."""
    rows = await (
        await db.execute(
            """
            SELECT id, signal_type, message_id, discord_message_id,
                   signal_value, context_snippet, created_at
            FROM interaction_signals
            WHERE processed = 0
            ORDER BY id ASC
            LIMIT ?
            """,
            (limit,),
        )
    ).fetchall()
    return [dict(r) for r in rows]


async def mark_signals_processed(
    db: aiosqlite.Connection,
    signal_ids: list[int],
) -> int:
    """Mark the given signal IDs as processed = 1."""
    clean_ids = [int(sid) for sid in signal_ids if sid is not None]
    if not clean_ids:
        return 0
    placeholders = ",".join("?" for _ in clean_ids)
    cur = await db.execute(
        f"UPDATE interaction_signals SET processed = 1 WHERE id IN ({placeholders})",
        clean_ids,
    )
    await db.commit()
    return int(cur.rowcount or 0)
