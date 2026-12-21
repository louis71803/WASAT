"""Business logic for personal diary CRUD, FTS5 trigram search with CJK fallback, and monthly metrics."""

import json
from collections import Counter
from datetime import UTC, datetime

import aiosqlite
from app.core.events import (
    MemoryDeleteRequestedEvent,
    MemoryIndexRequestedEvent,
    event_bus,
)
from app.diary.schemas import (
    DiaryEntryCreate,
    DiaryEntryResponse,
    DiaryEntryUpdate,
    MonthlyDiarySummary,
)


def _row_to_response(row: aiosqlite.Row) -> DiaryEntryResponse:
    d = dict(row)
    raw_tags = d.get("tags_json", "[]")
    try:
        tags = json.loads(raw_tags) if raw_tags else []
    except (json.JSONDecodeError, TypeError):
        tags = []
    return DiaryEntryResponse(
        id=int(d["id"]),
        entry_date=str(d["entry_date"]),
        title=str(d.get("title", "")),
        mood=str(d.get("mood", "neutral")),
        content=str(d["content"]),
        tags=tags,
        source=str(d.get("source", "manual")),
        agent_feedback=d.get("agent_feedback"),
        feedback_updated_at=d.get("feedback_updated_at"),
        created_at=str(d.get("created_at", "")),
        updated_at=str(d.get("updated_at", "")),
    )


async def create_diary_entry(db: aiosqlite.Connection, payload: DiaryEntryCreate) -> DiaryEntryResponse:
    """Create a new diary entry."""
    tags_json = json.dumps(payload.tags, ensure_ascii=False)
    now_iso = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
    cur = await db.execute(
        """
        INSERT INTO diary_entries (entry_date, title, mood, content, tags_json, source, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            payload.entry_date,
            payload.title.strip(),
            payload.mood.strip() or "neutral",
            payload.content.strip(),
            tags_json,
            payload.source,
            now_iso,
            now_iso,
        ),
    )
    await db.commit()
    entry_id = cur.lastrowid or 1
    await event_bus.publish(MemoryIndexRequestedEvent(source_type="diary", source_id=entry_id))
    res = await get_diary_entry(db, entry_id)
    assert res is not None
    return res


async def get_diary_entry(db: aiosqlite.Connection, entry_id: int) -> DiaryEntryResponse | None:
    """Fetch single diary entry by ID."""
    cur = await db.execute("SELECT * FROM diary_entries WHERE id = ?", (entry_id,))
    row = await cur.fetchone()
    if not row:
        return None
    return _row_to_response(row)


async def list_diary_entries(
    db: aiosqlite.Connection,
    month: str | None = None,
    q: str | None = None,
    mood: str | None = None,
    limit: int = 50,
) -> list[DiaryEntryResponse]:
    """List or search diary entries with FTS5 / LIKE query fallback."""
    clean_q = (q or "").strip()
    clean_month = (month or "").strip()
    clean_mood = (mood or "").strip()

    if clean_q:
        # If query is short (1-2 chars, e.g. CJK chars like '運動' or '讀'), FTS trigram may not match
        # so we gracefully fallback to SQL LIKE
        if len(clean_q) < 3:
            query = "SELECT * FROM diary_entries WHERE (content LIKE ? OR title LIKE ?)"
            params: list[str] = [f"%{clean_q}%", f"%{clean_q}%"]
            if clean_month:
                query += " AND entry_date LIKE ?"
                params.append(f"{clean_month}%")
            if clean_mood:
                query += " AND mood = ?"
                params.append(clean_mood)
            query += " ORDER BY entry_date DESC, id DESC LIMIT ?"
            params.append(str(limit))
            cur = await db.execute(query, params)
            rows = await cur.fetchall()
            return [_row_to_response(r) for r in rows]

        # Use FTS5 trigram table
        try:
            fts_query = (
                "SELECT d.* FROM diary_entries d "
                "JOIN diary_fts f ON d.id = f.rowid "
                "WHERE diary_fts MATCH ? "
            )
            # Escape quotes in query
            escaped_q = '"' + clean_q.replace('"', '""') + '"'
            params = [escaped_q]
            if clean_month:
                fts_query += " AND d.entry_date LIKE ?"
                params.append(f"{clean_month}%")
            if clean_mood:
                fts_query += " AND d.mood = ?"
                params.append(clean_mood)
            fts_query += " ORDER BY d.entry_date DESC, d.id DESC LIMIT ?"
            params.append(str(limit))
            cur = await db.execute(fts_query, params)
            rows = await cur.fetchall()
            if rows:
                return [_row_to_response(r) for r in rows]
        except (aiosqlite.Error, ValueError, KeyError):
            # Fall back to standard LIKE below on any sqlite / FTS error
            pass

        query = "SELECT * FROM diary_entries WHERE (content LIKE ? OR title LIKE ?)"
        params = [f"%{clean_q}%", f"%{clean_q}%"]
        if clean_month:
            query += " AND entry_date LIKE ?"
            params.append(f"{clean_month}%")
        if clean_mood:
            query += " AND mood = ?"
            params.append(clean_mood)
        query += " ORDER BY entry_date DESC, id DESC LIMIT ?"
        params.append(str(limit))
        cur = await db.execute(query, params)
        rows = await cur.fetchall()
        return [_row_to_response(r) for r in rows]

    # Standard filter
    query = "SELECT * FROM diary_entries WHERE 1=1"
    params = []
    if clean_month:
        query += " AND entry_date LIKE ?"
        params.append(f"{clean_month}%")
    if clean_mood:
        query += " AND mood = ?"
        params.append(clean_mood)
    query += " ORDER BY entry_date DESC, id DESC LIMIT ?"
    params.append(str(limit))
    cur = await db.execute(query, params)
    rows = await cur.fetchall()
    return [_row_to_response(r) for r in rows]


async def update_diary_entry(
    db: aiosqlite.Connection,
    entry_id: int,
    patch: DiaryEntryUpdate,
) -> DiaryEntryResponse | None:
    """Update a diary entry."""
    data = patch.model_dump(exclude_none=True)
    data.pop("request_feedback", None)
    if "tags" in data:
        data["tags_json"] = json.dumps(data.pop("tags"), ensure_ascii=False)
    if not data:
        return await get_diary_entry(db, entry_id)

    data["updated_at"] = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
    set_clauses = [f"{k} = ?" for k in data]
    params = [*list(data.values()), entry_id]
    cur = await db.execute(f"UPDATE diary_entries SET {', '.join(set_clauses)} WHERE id = ?", params)
    await db.commit()
    if cur.rowcount == 0:
        return None
    await event_bus.publish(MemoryIndexRequestedEvent(source_type="diary", source_id=entry_id))
    return await get_diary_entry(db, entry_id)


async def delete_diary_entry(db: aiosqlite.Connection, entry_id: int) -> bool:
    """Delete a diary entry."""
    cur = await db.execute("DELETE FROM diary_entries WHERE id = ?", (entry_id,))
    await db.commit()
    if cur.rowcount > 0:
        await event_bus.publish(MemoryDeleteRequestedEvent(source_type="diary", source_id=entry_id))
        return True
    return False


async def get_monthly_diary_summary(db: aiosqlite.Connection, month: str) -> MonthlyDiarySummary:
    """Compute monthly diary statistics and highlights for report generation."""
    cur = await db.execute(
        "SELECT * FROM diary_entries WHERE entry_date LIKE ? ORDER BY entry_date ASC",
        (f"{month}%",),
    )
    rows = await cur.fetchall()
    entries = [_row_to_response(r) for r in rows]

    mood_counter: Counter[str] = Counter()
    tag_counter: Counter[str] = Counter()
    highlights: list[dict[str, str]] = []

    manual_entries = [e for e in entries if e.source != "auto_digest"]
    stat_entries = manual_entries if manual_entries else entries

    for e in stat_entries:
        mood_counter[e.mood] += 1
        for t in e.tags:
            tag_counter[t] += 1
        if len(highlights) < 5:
            snippet = e.content.replace("\n", " ")[:80]
            highlights.append({
                "date": e.entry_date,
                "title": e.title or f"{e.entry_date} 日記",
                "mood": e.mood,
                "snippet": snippet,
            })

    top_tags = [{"tag": tag, "count": count} for tag, count in tag_counter.most_common(5)]

    return MonthlyDiarySummary(
        month=month,
        total_entries=len(stat_entries),
        mood_counts=dict(mood_counter),
        top_tags=top_tags,
        highlights=highlights,
    )
