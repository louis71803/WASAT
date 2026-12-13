"""Agent tools for personal diary recording and retrieval."""

from datetime import date
from typing import Any

import aiosqlite

from app.diary.schemas import DiaryEntryCreate
from app.diary.service import create_diary_entry, list_diary_entries

WRITE_DIARY_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "write_diary",
        "description": "Write or record a personal journal/diary entry for the user.",
        "parameters": {
            "type": "object",
            "properties": {
                "content": {
                    "type": "string",
                    "description": "The diary entry content (supports Markdown format).",
                },
                "title": {
                    "type": "string",
                    "description": "Optional title for this diary entry.",
                },
                "mood": {
                    "type": "string",
                    "description": "Mood or emotional state (e.g. 'happy', 'calm', 'tired', 'excited', 'neutral').",
                },
                "entry_date": {
                    "type": "string",
                    "description": "Optional date formatted as YYYY-MM-DD (defaults to today).",
                },
                "tags": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional list of tags/keywords.",
                },
            },
            "required": ["content"],
        },
    },
}

SEARCH_DIARY_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "search_diary",
        "description": "Search past diary entries by keyword or query (using FTS5 trigram or substring matching).",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search keyword or text to look for in past diaries.",
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of entries to return (default 5).",
                },
            },
            "required": ["query"],
        },
    },
}


async def execute_write_diary(
    db: aiosqlite.Connection,
    *,
    content: str,
    title: str = "",
    mood: str = "neutral",
    entry_date: str | None = None,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    """Execute writing a diary entry."""
    clean_content = content.strip()
    if not clean_content:
        return {"status": "error", "message": "日記內容不可為空。"}

    target_date = (entry_date or "").strip() or date.today().isoformat()
    entry = await create_diary_entry(
        db,
        DiaryEntryCreate(
            entry_date=target_date,
            title=title.strip(),
            mood=mood.strip() or "neutral",
            content=clean_content,
            tags=[t.strip() for t in (tags or []) if t.strip()],
            source="agent",
        ),
    )
    return {
        "status": "success",
        "message": f"已成功記錄 {entry.entry_date} 的日記「{entry.title or '未命名日記'}」！",
        "entry": entry.model_dump(),
    }


async def execute_search_diary(
    db: aiosqlite.Connection,
    *,
    query: str,
    limit: int = 5,
) -> dict[str, Any]:
    """Execute searching past diary entries."""
    clean_q = query.strip()
    if not clean_q:
        return {"status": "error", "message": "搜尋關鍵字不可為空。"}

    entries = await list_diary_entries(db, q=clean_q, limit=max(1, limit))
    return {
        "status": "success",
        "count": len(entries),
        "entries": [e.model_dump() for e in entries],
    }
