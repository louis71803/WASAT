"""Unified Phase-4 living companion context assembly and minimal loop integration helpers."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import aiosqlite

from app.agent.lorebook import match_lore_entries
from app.agent.open_loops import list_mature_open_loops
from app.agent.persona import get_active_persona_row
from app.agent.persona_state import (
    PLAYFUL_SUPPRESS_TAGS,
    get_active_mood_residue,
    get_persona_life_slice,
    record_mood_from_avatar_cue,
)
from app.core.config import get_settings


def _trim(text: str, limit: int) -> str:
    cleaned = (text or "").strip().replace("\n", " ")
    return cleaned if len(cleaned) <= limit else cleaned[:limit].rstrip()


async def build_living_companion_block(
    db: aiosqlite.Connection,
    *,
    persona_id: int,
    persona_name: str,
    avatar_pack_id: str | None,
    user_text: str,
    user_mood_energy: str = "neutral",
    is_casual_or_opening: bool = False,
    tz_name: str = "Asia/Taipei",
    now_utc: datetime | None = None,
) -> str:
    """Assemble strictly budgeted living companion cues; returns '' when nothing triggers."""
    time_slot, slice_text = get_persona_life_slice(persona_id, persona_name, avatar_pack_id, tz_name, now_utc=now_utc)
    lines: list[str] = []

    residue = await get_active_mood_residue(db, persona_id, now_utc=now_utc)
    if residue is not None:
        is_distressed = user_mood_energy in ("tired_low", "stressed")
        is_playful = residue["source"] == "poke" or residue["mood_tag"] in PLAYFUL_SUPPRESS_TAGS
        if not (is_distressed and is_playful):
            summary = _trim(str(residue["mood_summary"]), 40)
            if summary:
                lines.append(f"- 近期情緒餘韻：{summary}")

    if is_casual_or_opening and slice_text.strip():
        lines.append(f"- 當下背景氛圍（僅供自然帶感，切勿每輪生硬報備）：{_trim(slice_text, 45)}")

    mature_loops = await list_mature_open_loops(db, now_utc=now_utc, limit=2)
    if mature_loops:
        parts: list[str] = []
        used = 0
        for lp in mature_loops:
            orig_pid, orig_name = lp.get("origin_persona_id"), str(lp.get("origin_persona_name") or "").strip()
            origin_tag = f"[聽{orig_name}提起]" if orig_name and orig_pid is not None and int(orig_pid) != persona_id else ""
            note = _trim(str(lp["context_note"]), 26)
            seg = f"{origin_tag}{_trim(str(lp['title']), 32)}" + (f"({note})" if note else "")
            if used + len(seg) > 90:
                if not parts:
                    parts.append(_trim(seg, 90))
                break
            parts.append(seg)
            used += len(seg)
        if parts:
            lines.append(f"- 惦記事項（僅於對話自然時輕輕順口關心一句，切勿打斷記帳／排程正事）：{'；'.join(parts)}")

    matched_lore = await match_lore_entries(db, persona_id, user_text, time_slot, max_entries=2, max_chars=160)
    if matched_lore:
        lore_text = "；".join(str(item["content"]) for item in matched_lore if item.get("content"))
        if lore_text:
            lines.append(f"- 世界觀彩蛋：{_trim(lore_text, 160)}")

    return "\n".join(lines)


async def _resolve_conversation_persona(
    db: aiosqlite.Connection,
    conversation_id: int | None,
) -> tuple[int, str, str | None]:
    candidate_pid: int | None = None
    if conversation_id is not None:
        c_row = await (await db.execute("SELECT persona_id FROM conversations WHERE id = ?", (conversation_id,))).fetchone()
        if c_row and c_row["persona_id"] is not None:
            candidate_pid = int(c_row["persona_id"])
    if candidate_pid is not None:
        p_row = await (await db.execute("SELECT id, name, avatar_pack_id FROM personas WHERE id = ?", (candidate_pid,))).fetchone()
        if p_row:
            return int(p_row["id"]), str(p_row["name"]), dict(p_row).get("avatar_pack_id")
    active = await get_active_persona_row(db)
    return (int(active["id"]), str(active["name"]), active.get("avatar_pack_id")) if active else (1, "W.A.S.A.T.", None)


async def _has_idle_gap_over_45m(db: aiosqlite.Connection, conversation_id: int, now_utc: datetime) -> bool:
    rows = await (
        await db.execute(
            "SELECT created_at FROM messages WHERE conversation_id = ? AND role IN ('user', 'assistant') "
            "ORDER BY id DESC LIMIT 2",
            (conversation_id,),
        )
    ).fetchall()
    if len(rows) < 2:
        return True
    raw = str(rows[1]["created_at"] or "").strip()
    if not raw:
        return False
    try:
        prev_dt = datetime.fromisoformat(raw)
        prev_dt = prev_dt.replace(tzinfo=UTC) if prev_dt.tzinfo is None else prev_dt.astimezone(UTC)
        return (now_utc - prev_dt) >= timedelta(minutes=45)
    except ValueError:
        return False


async def prepare_turn_living_context(
    db: aiosqlite.Connection,
    *,
    conversation_id: int,
    user_text: str,
    current_conv_msg_count: int,
    mood_energy: str,
    selected_domains: set[str] | None,
) -> str:
    """Resolve persona, timezone, and casual/opening gate, then build living companion block."""
    pid, pname, pack_id = await _resolve_conversation_persona(db, conversation_id)
    tz_row = await (await db.execute("SELECT value FROM app_settings WHERE key = 'timezone'")).fetchone()
    tz_name = (str(tz_row["value"]).strip() if tz_row else "") or get_settings().wasat_timezone
    now_utc = datetime.now(UTC)
    is_casual = (
        current_conv_msg_count == 0
        or (selected_domains is not None and len(selected_domains) == 0)
        or await _has_idle_gap_over_45m(db, conversation_id, now_utc)
    )
    return await build_living_companion_block(
        db, persona_id=pid, persona_name=pname, avatar_pack_id=pack_id,
        user_text=user_text, user_mood_energy=mood_energy,
        is_casual_or_opening=is_casual, tz_name=tz_name, now_utc=now_utc,
    )


async def persist_turn_mood_residue(
    db: aiosqlite.Connection,
    conversation_id: int,
    avatar_cue_dict: dict[str, Any] | None,
) -> None:
    """Persist Gate-4 mood residue for the conversation's persona when expression is significant."""
    if not isinstance(avatar_cue_dict, dict):
        return
    expr = avatar_cue_dict.get("expression")
    if isinstance(expr, str) and expr.strip():
        pid, _, _ = await _resolve_conversation_persona(db, conversation_id)
        await record_mood_from_avatar_cue(db, pid, expr)
