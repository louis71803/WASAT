"""Track-A Dreamer interest signal persistence with tombstone and private-name screening."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

import aiosqlite

from app.agent.tombstones import is_text_blocked_by_hashes, load_tombstone_hashes
from app.memory_consolidation.context_loader import safe_truncate
from app.web_radar.interests import record_interest_signal


async def apply_inferred_interests(
    db: aiosqlite.Connection,
    interest_signals: Any,
    *,
    tombstones: set[str] | None = None,
    now_utc: datetime | None = None,
) -> int:
    """Persist 0..2 privacy-screened public interest signals with tombstone & name blocking."""
    if not isinstance(interest_signals, list) or not interest_signals:
        return 0
    hashes = tombstones if tombstones is not None else await load_tombstone_hashes(db)
    blocked_names: set[str] = set()
    for row in await (await db.execute("SELECT name, aliases_json FROM people_entities")).fetchall():
        if str(row["name"] or "").strip():
            blocked_names.add(str(row["name"]).strip())
        try:
            for alias in json.loads(str(row["aliases_json"] or "[]")):
                if str(alias or "").strip():
                    blocked_names.add(str(alias).strip())
        except (json.JSONDecodeError, TypeError):
            pass
    for row in await (await db.execute("SELECT name FROM personas")).fetchall():
        if str(row["name"] or "").strip():
            blocked_names.add(str(row["name"]).strip())

    saved = 0
    for item in interest_signals[:2]:
        if not isinstance(item, dict):
            continue
        topic = str(item.get("topic") or "").strip()
        hint = safe_truncate(str(item.get("source_hint") or ""), 120)
        if not topic or is_text_blocked_by_hashes([topic, hint], hashes):
            continue
        res = await record_interest_signal(
            db,
            topic=topic,
            source_hint=hint,
            is_event=bool(item.get("is_event", False)),
            source="auto_inferred",
            blocked_names=blocked_names,
            now_utc=now_utc,
        )
        if res is not None:
            saved += 1
    return saved
