"""Gentle time decay and natural-language impression formatting for Auto-Recall memories."""

from __future__ import annotations

import math
from datetime import UTC, date, datetime
from typing import Protocol

from app.agent.persona import get_local_now

DECAY_FLOOR = 0.78
DECAY_AMPLITUDE = 0.22
DECAY_HALF_LIFE_DAYS = 30.0


class RecallHitLike(Protocol):
    """Minimal read-only shape of a vector search hit for formatting."""

    source_type: str
    conversation_id: int | None
    content_preview: str
    similarity: float
    created_at: str


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _parse_utc_timestamp(raw_ts: str) -> datetime | None:
    cleaned = (raw_ts or "").strip()
    if not cleaned:
        return None
    if len(cleaned) == 10 and cleaned[4] == "-" and cleaned[7] == "-":
        try:
            d = date.fromisoformat(cleaned)
            return datetime(d.year, d.month, d.day, tzinfo=UTC)
        except ValueError:
            return None
    try:
        return _ensure_utc(datetime.fromisoformat(cleaned.replace("Z", "+00:00").replace(" ", "T")))
    except ValueError:
        return None


def format_local_timestamp(raw_ts: str, tz_name: str) -> str:
    """Format a UTC timestamp string into local 'YYYY-MM-DD HH:MM' while preserving date-only strings."""
    cleaned = (raw_ts or "").strip()
    if not cleaned or (len(cleaned) == 10 and cleaned[4] == "-" and cleaned[7] == "-"):
        return cleaned
    try:
        local_dt, _ = get_local_now(tz_name, now_utc=datetime.fromisoformat(cleaned))
        return local_dt.strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return cleaned


def apply_gentle_time_decay(similarity: float, created_at_utc: str, now_utc: datetime) -> float:
    """Apply gentle 30-day half-life decay with a permanent 0.78 floor so old memories stay retrievable."""
    created_dt = _parse_utc_timestamp(created_at_utc)
    if created_dt is None:
        return similarity
    age_days = max(0.0, (_ensure_utc(now_utc) - created_dt).total_seconds() / 86400.0)
    decay = DECAY_FLOOR + DECAY_AMPLITUDE * math.exp(-age_days * math.log(2.0) / DECAY_HALF_LIFE_DAYS)
    return similarity * decay


def format_relative_memory_time(created_at_utc: str, now_utc: datetime, tz_name: str) -> str:
    """Format a UTC timestamp or YYYY-MM-DD date as a natural Traditional Chinese relative phrase."""
    cleaned = (created_at_utc or "").strip()
    if not cleaned:
        return "先前"
    now_local, _ = get_local_now(tz_name, now_utc=_ensure_utc(now_utc))
    now_date = now_local.date()

    if len(cleaned) == 10 and cleaned[4] == "-" and cleaned[7] == "-":
        try:
            target_date = date.fromisoformat(cleaned)
        except ValueError:
            return "先前"
    else:
        created_dt = _parse_utc_timestamp(cleaned)
        if created_dt is None:
            return "先前"
        target_date = get_local_now(tz_name, now_utc=created_dt)[0].date()

    days = (now_date - target_date).days
    if days <= 0:
        return "今天"
    if days == 1:
        return "昨天"
    if days == 2:
        return "前天"
    if days <= 13:
        return f"{days} 天前"
    if days <= 27:
        return f"{days // 7} 週前"
    month_diff = (now_date.year * 12 + now_date.month) - (target_date.year * 12 + target_date.month)
    return "上個月" if month_diff == 1 else f"{target_date.year}年{target_date.month}月"


def format_auto_recall_block(
    hits: list[RecallHitLike], persona_names: dict[int, str], tz_name: str, now_utc: datetime
) -> str:
    """Render recalled memory hits in natural impression prose without engineering scores or pipes."""
    lines: list[str] = []
    for hit in hits:
        rel_time = format_relative_memory_time(hit.created_at, now_utc, tz_name)
        snippet = " ".join(hit.content_preview.replace("|||", " ").replace("\n", " ").split())[:180]
        if hit.source_type == "diary":
            lines.append(f"- {rel_time}（日記）：{snippet}")
        else:
            p_name = persona_names.get(hit.conversation_id or 0)
            tag = f"與 {p_name} 聊過" if p_name else "先前聊過"
            lines.append(f"- {rel_time}（{tag}）：{snippet}")
    return (
        "## Recalled Relevant Memories (Auto-Retrieved)\n"
        "(Read-only historical facts; if a snippet is from another companion, keep YOUR OWN persona voice and never mimic their catchphrases.)\n"
        + "\n".join(lines)
    )
