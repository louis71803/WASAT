"""10-domain dynamic tool selector, active state locks (Locks 1–9), and feature-toggle filter."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import aiosqlite

from app.agent.schemas import AttachmentSummary
from app.agent.tool_definitions import (
    SAVE_USER_PREFERENCE_SCHEMA,
    TOOLS_BY_DOMAIN,
)
from app.agent.turn_locks import (
    IMPLICIT_COMPLETION_RE,
    clip_todo_hint,
    extract_last_turn_tool_domains,
    has_implicit_completion_cue,
    has_non_gif_web_url,
    has_recall_backref_cue,
    has_sticker_request_cue,
    match_pending_todos_by_text,
)
from app.notifications.service import list_recent_pending_notifications
from app.scheduler.pomodoro import pomodoro_manager
from app.settings.service import get_runtime_settings
from app.stickers.config import is_sticker_enabled
from app.web_radar.config import is_web_radar_enabled

# Backward-compatible aliases for tests importing internal symbols
_IMPLICIT_COMPLETION_RE = IMPLICIT_COMPLETION_RE
_extract_last_turn_tool_domains = extract_last_turn_tool_domains
_has_non_gif_web_url = has_non_gif_web_url


async def collect_active_state_locks(
    db: aiosqlite.Connection,
    conversation_id: int,
    history: list[dict[str, Any]],
    bound_attachments: list[AttachmentSummary],
    *,
    fast_path: bool = False,
    user_message: str = "",
) -> tuple[set[str], list[str]]:
    """Gather zero-cost (<1ms) active state hard locks (Locks 1–9) without external HTTP calls."""
    locked: set[str] = set()
    hints: list[str] = []

    # Lock 1: Pending transaction draft in current conversation (within 24h, pure SQLite)
    draft_row = await (
        await db.execute(
            """
            SELECT 1 FROM transaction_drafts
            WHERE conversation_id = ?
              AND status = 'pending'
              AND created_at >= datetime('now', '-24 hours')
            LIMIT 1
            """,
            (conversation_id,),
        )
    ).fetchone()
    if draft_row is not None:
        locked.add("finance")
        hints.append("pending_transaction_draft")

    # Lock 2: Unexpired pending safe-forget plan
    now_iso = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        forget_row = await (
            await db.execute(
                "SELECT 1 FROM forget_plans WHERE status = 'pending' AND expires_at > ? LIMIT 1",
                (now_iso,),
            )
        ).fetchone()
    except aiosqlite.OperationalError:
        forget_row = None
    if forget_row is not None:
        locked.add("forget")
        hints.append("pending_forget_plan")

    # Lock 3: Pending notifications within the last 6 hours
    pending_notifs = await list_recent_pending_notifications(db, hours=6, limit=3)
    if pending_notifs:
        locked.add("notification")
        hints.append("pending_notifications")

    # Lock 4: Active/paused Pomodoro + 1-turn sticky tool domains from previous turn
    if pomodoro_manager.get_status().status in ("running", "paused"):
        locked.add("schedule")
        hints.append("active_pomodoro")
    sticky_domains = extract_last_turn_tool_domains(history)
    if sticky_domains:
        locked.update(sticky_domains)
        hints.append(f"prev_tools:{','.join(sorted(sticky_domains))}")

    # Lock 5: Current-turn attachments and their classified categories
    if bound_attachments:
        locked.add("attachment")
        cats = sorted({a.file_category for a in bound_attachments})
        hints.append(f"attachments:{','.join(cats)}")
        if fast_path:
            locked.update({"finance", "schedule"})
        for att in bound_attachments:
            if att.file_category == "receipt_invoice":
                locked.add("finance")
            elif att.file_category == "schedule_poster":
                locked.add("schedule")

    # Lock 6: Implicit completion report OR Vision-excerpt <-> pending todo match (<1ms SQLite)
    try:
        todo_rows = await (
            await db.execute(
                """
                SELECT title FROM schedule_items
                WHERE status = 'pending' AND kind IN ('todo', 'reminder')
                ORDER BY COALESCE(start_at, remind_at, created_at) ASC
                LIMIT 15
                """
            )
        ).fetchall()
    except aiosqlite.OperationalError:
        todo_rows = []
    if todo_rows:
        all_titles = [str(r["title"] or "").strip() for r in todo_rows if str(r["title"] or "").strip()]
        vision_texts = [a.extracted_text for a in bound_attachments if a.extracted_text]
        vision_matched, user_matched = match_pending_todos_by_text(
            all_titles, vision_texts=vision_texts, user_message=user_message
        )
        if has_implicit_completion_cue(user_message):
            locked.add("schedule")
            hints.append("implicit_task_completion")
        if vision_matched:
            locked.add("schedule")
            matched_clips = [clip_todo_hint(t) for t in vision_matched[:3]]
            hints.append(f"vision_matched_todos: [{'; '.join(matched_clips)}]")

        prioritized: list[str] = []
        for title in (*vision_matched, *user_matched, *all_titles):
            if title not in prioritized:
                prioritized.append(title)
            if len(prioritized) >= 3:
                break
        if prioritized:
            hints.append(f"Pending todos: [{'; '.join(clip_todo_hint(t) for t in prioritized)}]")

    # Lock 7: Explicit user URL with Web Radar enabled -> auto-lock web_search domain (skip pure GIF CDN links)
    if user_message and has_non_gif_web_url(user_message) and await is_web_radar_enabled(db):
        locked.add("web_search")
        hints.append("user_url_present")

    # Lock 8: Sticker/GIF request with sticker module enabled -> auto-lock attachment domain
    if has_sticker_request_cue(user_message) and await is_sticker_enabled(db):
        locked.add("attachment")
        hints.append("sticker_request")

    # Lock 9: Historical backref keywords -> lock memory_search and force Gate 1 needs_recall=True
    if has_recall_backref_cue(user_message):
        locked.add("memory_search")
        hints.append("recall_backref")

    return locked, hints


def resolve_turn_decision_outcome(
    turn_decision: Any,
    lock_hints: list[str],
) -> tuple[set[str] | None, bool, str, str]:
    """Merge Gate 1 routing verdict with Lock 9 force-recall flag into turn routing state."""
    force_recall = "recall_backref" in lock_hints
    if turn_decision.used_fallback:
        return None, True, "", "neutral"
    selected_domains: set[str] | None = set(turn_decision.tool_domains)
    needs_recall = bool(turn_decision.needs_memory_recall) or force_recall
    tone_guidance = format_turn_guidance_hint(
        turn_decision.user_mood_energy,
        turn_decision.tone_hint,
        turn_decision.target_file_categories,
    )
    return selected_domains, needs_recall, tone_guidance, str(turn_decision.user_mood_energy)


def build_recent_history_summary(history: list[dict[str, Any]], max_turns: int = 3) -> str:
    """Build a compact 3-message snippet from recent user/assistant turns for Gate 1 context."""
    lines: list[str] = []
    for msg in history:
        role = str(msg.get("role") or "")
        if role not in ("user", "assistant"):
            continue
        content = str(msg.get("content") or "").replace("\n", " ").strip()
        if not content:
            continue
        label = "U" if role == "user" else "A"
        lines.append(f"{label}: {content[:140]}")
    return "\n".join(lines[-max_turns:])


def format_turn_guidance_hint(
    mood_energy: str,
    tone_hint: str,
    target_file_categories: list[str],
) -> str:
    """Format concise mood/tone and attachment-category guidance for System Prompt injection."""
    lines: list[str] = []
    if tone_hint.strip():
        lines.append(f"- Tone & Empathy ({mood_energy}): {tone_hint.strip()}")
    elif mood_energy in ("tired_low", "stressed"):
        lines.append(f"- Tone & Empathy ({mood_energy}): 使用者目前能量偏低或有壓力，請先簡短溫柔承接，勿說教。")
    if target_file_categories:
        cats_str = ", ".join(target_file_categories)
        lines.append(f"- Attachment Search Hint: 查詢歷史附件時請優先篩選 file_category: {cats_str}")
    return "\n".join(lines)


async def build_active_tools_for_turn(
    db: aiosqlite.Connection,
    selected_domains: set[str] | None,
    locked_domains: set[str],
) -> tuple[list[dict[str, Any]], set[str]]:
    """Assemble turn tools honoring feature toggles, active locks, and always-on save_user_preference."""
    rt = await get_runtime_settings(db)
    disabled: set[str] = set()
    if not rt.feature_diary_enabled:
        disabled.add("diary")
    if not rt.feature_habits_enabled:
        disabled.add("habit")
    if not await is_web_radar_enabled(db):
        disabled.add("web_search")

    if selected_domains is None:
        final_domains = {d for d in TOOLS_BY_DOMAIN if d not in disabled}
    else:
        final_domains = (set(selected_domains) | set(locked_domains)) - disabled

    sticker_on = await is_sticker_enabled(db)
    tools: list[dict[str, Any]] = []
    seen_names: set[str] = set()
    for domain, schemas in TOOLS_BY_DOMAIN.items():
        if domain not in final_domains:
            continue
        for schema in schemas:
            name = str(schema["function"]["name"])
            if name == "send_sticker" and not sticker_on:
                continue
            if name not in seen_names:
                tools.append(schema)
                seen_names.add(name)

    # Always keep ultra-lightweight save_user_preference (~160 tokens) to prevent missed L1 rules
    if "save_user_preference" not in seen_names:
        tools.append(SAVE_USER_PREFERENCE_SCHEMA)

    return tools, final_domains
