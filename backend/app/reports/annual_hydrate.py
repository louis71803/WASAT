"""Shared persona resolution, placeholder rendering, and review hydration helpers."""

from __future__ import annotations

import json
from typing import Any

import aiosqlite
from app.agent.persona import ensure_default_persona, resolve_active_persona_id
from app.core.persona_vars import load_persona_var_values, render_persona_placeholders
from app.reports.annual_aggregator import build_question_clues
from app.reports.annual_schemas import ActionSuggestionItem, AnnualReviewResponse
from app.reports.goals_service import list_review_goals

VALID_GOAL_TYPES = {"annual_goal", "monthly_experiment", "keep_practice"}


def render_nested_placeholders(obj: Any, *, user_name: str, bot_name: str) -> Any:
    """Recursively replace {{USER_NAME}} / {{BOT_NAME}} in strings, lists, and dicts."""
    if isinstance(obj, str):
        return render_persona_placeholders(obj, user_name=user_name, bot_name=bot_name)
    if isinstance(obj, list):
        return [render_nested_placeholders(x, user_name=user_name, bot_name=bot_name) for x in obj]
    if isinstance(obj, dict):
        return {k: render_nested_placeholders(v, user_name=user_name, bot_name=bot_name) for k, v in obj.items()}
    return obj


def parse_action_suggestions(raw_items: Any) -> list[ActionSuggestionItem]:
    """Safely deserialize stored or LLM-produced action suggestion cards."""
    if not isinstance(raw_items, list):
        return []
    result: list[ActionSuggestionItem] = []
    for item in raw_items[:6]:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()[:80]
        if not title:
            continue
        raw_type = str(item.get("goal_type") or "monthly_experiment").strip()
        gtype = raw_type if raw_type in VALID_GOAL_TYPES else "monthly_experiment"
        result.append(
            ActionSuggestionItem(
                title=title,
                goal_type=gtype,  # type: ignore[arg-type]
                category=str(item.get("category") or "life").strip()[:48] or "life",
                why_note=str(item.get("why_note") or "").strip()[:240],
            )
        )
    return result


async def resolve_persona(
    db: aiosqlite.Connection,
    persona_id: int | None,
) -> tuple[int, str, str]:
    """Resolve target or active persona with rendered {{USER_NAME}}/{{BOT_NAME}} placeholders."""
    await ensure_default_persona(db)
    pid = persona_id if persona_id is not None else await resolve_active_persona_id(db)
    row = await (await db.execute("SELECT id, name, content_md FROM personas WHERE id = ?", (pid,))).fetchone()
    if row is None:
        row = await (await db.execute("SELECT id, name, content_md FROM personas WHERE is_active = 1 LIMIT 1")).fetchone()
    if row is None:
        return 1, "W.A.S.A.T.", "You are a warm, thoughtful life companion."
    p_name = str(row["name"])
    u_name, b_name = await load_persona_var_values(db, fallback_bot_name=p_name)
    return int(row["id"]), p_name, render_persona_placeholders(str(row["content_md"]), user_name=u_name, bot_name=b_name)


async def load_answers_map(db: aiosqlite.Connection, review_id: int) -> dict[str, str]:
    rows = await (
        await db.execute(
            "SELECT question_id, answer_md FROM annual_review_answers WHERE review_id = ? ORDER BY question_id ASC",
            (review_id,),
        )
    ).fetchall()
    return {str(r["question_id"]): str(r["answer_md"] or "") for r in rows if str(r["answer_md"] or "").strip()}


async def hydrate_review(
    db: aiosqlite.Connection,
    row: aiosqlite.Row,
    *,
    clues_override: dict[str, list[str]] | None = None,
) -> AnnualReviewResponse:
    """Hydrate a DB annual_reviews row with answers, clues, action suggestions, and cross-year goals."""
    d = dict(row)
    year = int(d["review_year"])
    stats = json.loads(d["stats_json"] or "{}")
    ai_summary = json.loads(d["ai_summary_json"] or "{}")
    answers = await load_answers_map(db, int(d["id"]))
    pid = int(d["persona_id"]) if d.get("persona_id") is not None else None
    pname: str | None = None
    if pid is not None:
        p_row = await (await db.execute("SELECT name FROM personas WHERE id = ?", (pid,))).fetchone()
        pname = str(p_row["name"]) if p_row else None

    clues = clues_override if clues_override is not None else build_question_clues(stats, {})
    return AnnualReviewResponse(
        id=int(d["id"]), review_year=year, start_date=str(d["start_date"]), end_date=str(d["end_date"]),
        persona_id=pid, persona_name=pname, stats=stats, ai_summary=ai_summary,
        companion_letter=str(d["companion_letter"] or ""),
        reflection_synthesis_md=str(d["reflection_synthesis_md"] or ""),
        action_suggestions=parse_action_suggestions(ai_summary.get("reflection_action_suggestions")),
        answers=answers, answered_count=len(answers), question_clues=clues,
        goals_current_year=await list_review_goals(db, target_year=year),
        goals_next_year=await list_review_goals(db, target_year=year + 1),
        generated_at=str(d["generated_at"]), updated_at=str(d["updated_at"]),
    )
