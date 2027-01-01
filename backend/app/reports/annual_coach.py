"""Annual reflection Q&A persistence, structured synthesis, and Goal Coach service."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any

import aiosqlite
from app.core.persona_vars import load_persona_var_values, render_persona_placeholders
from app.llm.base import LLMConfigurationError
from app.llm.factory import get_llm_client_for_role
from app.reports.annual_hydrate import (
    VALID_GOAL_TYPES,
    hydrate_review,
    load_answers_map,
    parse_action_suggestions,
    resolve_persona,
)
from app.reports.annual_prompts import (
    build_goal_coach_prompts,
    build_synthesis_prompts,
    parse_annual_ai_json,
)
from app.reports.annual_questions import get_question_title_map
from app.reports.annual_schemas import (
    ActionSuggestionItem,
    AnnualAnswerEntry,
    AnnualReviewResponse,
    GoalCoachRequest,
    GoalCoachResponse,
    GoalCoachStep,
)

logger = logging.getLogger("reports.annual_coach")
_VALID_GOAL_TYPES = VALID_GOAL_TYPES


def _parse_coach_steps(raw_steps: Any, fallback_cat: str) -> list[GoalCoachStep]:
    if not isinstance(raw_steps, list):
        return []
    steps: list[GoalCoachStep] = []
    for item in raw_steps[:3]:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()[:80]
        if not title:
            continue
        gtype = str(item.get("goal_type") or "monthly_experiment").strip()
        raw_days = item.get("suggested_check_in_days", 30)
        days = int(raw_days) if isinstance(raw_days, int) and 7 <= raw_days <= 365 else 30
        steps.append(
            GoalCoachStep(
                title=title,
                goal_type=gtype if gtype in _VALID_GOAL_TYPES else "monthly_experiment",  # type: ignore[arg-type]
                category=str(item.get("category") or fallback_cat or "life").strip()[:48],
                why_note=str(item.get("why_note") or "").strip()[:240],
                suggested_check_in_days=days,
            )
        )
    return steps


async def save_annual_answers(
    db: aiosqlite.Connection, year: int, entries: list[AnnualAnswerEntry]
) -> AnnualReviewResponse:
    """Persist single or batch handwritten answers without requiring prior AI generation."""
    row = await (await db.execute("SELECT id FROM annual_reviews WHERE review_year = ?", (year,))).fetchone()
    if row is None:
        now_iso = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
        cur = await db.execute(
            "INSERT INTO annual_reviews (review_year, start_date, end_date, generated_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (year, f"{year}-01-01", f"{year}-12-31", now_iso, now_iso),
        )
        review_id = int(cur.lastrowid or 1)
    else:
        review_id = int(row["id"])

    for item in entries:
        await db.execute(
            """
            INSERT INTO annual_review_answers (review_id, question_id, answer_md, updated_at)
            VALUES (?, ?, ?, datetime('now'))
            ON CONFLICT(review_id, question_id) DO UPDATE SET
                answer_md = excluded.answer_md, updated_at = datetime('now')
            """,
            (review_id, item.question_id.strip().upper(), item.answer_md.strip()),
        )
    await db.execute("UPDATE annual_reviews SET updated_at = datetime('now') WHERE id = ?", (review_id,))
    await db.commit()
    full_row = await (await db.execute("SELECT * FROM annual_reviews WHERE id = ?", (review_id,))).fetchone()
    assert full_row is not None
    return await hydrate_review(db, full_row)


async def synthesize_annual_reflections(
    db: aiosqlite.Connection, year: int, *, persona_id: int | None = None
) -> AnnualReviewResponse:
    """Ask Worker LLM to synthesize recurring themes and adoptable action cards from answers."""
    row = await (await db.execute("SELECT * FROM annual_reviews WHERE review_year = ?", (year,))).fetchone()
    if not row:
        raise KeyError(f"Annual review for {year} not found")
    answers = await load_answers_map(db, int(row["id"]))
    if not answers:
        raise ValueError("尚未填寫任何自省題目，請先寫下至少一題再提煉線索。")

    title_map = get_question_title_map(review_year=year)
    pairs = [(qid, title_map.get(qid, qid), text) for qid, text in sorted(answers.items())]
    _, p_name, persona_md = await resolve_persona(db, persona_id or row["persona_id"])
    u_name, b_name = await load_persona_var_values(db, fallback_bot_name=p_name)
    sys_prompt, user_prompt = build_synthesis_prompts(year, persona_md, pairs)

    synthesis_md = (
        f"## ✨ {year} 慢想自省提煉\n\n"
        f"- 你已留下 **{len(pairs)}** 題真實記錄。\n"
        "- 建議挑選 1–2 個最有感的關鍵做法，加入下方「跨年目標閉環」並在回看日確認進展。"
    )
    suggestions: list[ActionSuggestionItem] = []
    try:
        llm = await get_llm_client_for_role(db, "worker")
        resp = await llm.chat(
            messages=[{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_prompt}],
            temperature=0.7,
        )
        raw = resp.content.strip()
        parsed = parse_annual_ai_json(raw)
        if parsed and isinstance(parsed.get("synthesis_md"), str) and parsed["synthesis_md"].strip():
            synthesis_md = parsed["synthesis_md"].strip()
            suggestions = parse_action_suggestions(parsed.get("action_suggestions"))
        elif raw:
            synthesis_md = raw
    except (LLMConfigurationError, OSError, ValueError, KeyError) as exc:
        logger.warning("Reflection synthesis LLM offline, using fallback: %s", exc)

    synthesis_md = render_persona_placeholders(synthesis_md, user_name=u_name, bot_name=b_name)
    cleaned = [
        ActionSuggestionItem(
            title=render_persona_placeholders(s.title, user_name=u_name, bot_name=b_name),
            goal_type=s.goal_type, category=s.category,
            why_note=render_persona_placeholders(s.why_note, user_name=u_name, bot_name=b_name),
        )
        for s in suggestions
    ]
    ai_summary = json.loads(row["ai_summary_json"] or "{}")
    ai_summary["reflection_action_suggestions"] = [s.model_dump() for s in cleaned]
    await db.execute(
        "UPDATE annual_reviews SET reflection_synthesis_md = ?, ai_summary_json = ?, updated_at = datetime('now') WHERE id = ?",
        (synthesis_md, json.dumps(ai_summary, ensure_ascii=False), row["id"]),
    )
    await db.commit()
    updated = await (await db.execute("SELECT * FROM annual_reviews WHERE id = ?", (row["id"],))).fetchone()
    assert updated is not None
    return await hydrate_review(db, updated)


async def _load_brief_review_context(db: aiosqlite.Connection, target_year: int) -> str:
    row = await (
        await db.execute(
            "SELECT ai_summary_json, reflection_synthesis_md FROM annual_reviews WHERE review_year IN (?, ?) ORDER BY review_year DESC LIMIT 1",
            (target_year - 1, target_year),
        )
    ).fetchone()
    if not row:
        return ""
    parts: list[str] = []
    try:
        patterns = json.loads(str(row["ai_summary_json"] or "{}")).get("recurring_patterns") or []
        if patterns:
            parts.append("反覆線索：" + "、".join(str(x) for x in patterns[:3]))
    except json.JSONDecodeError:
        pass
    if synth := str(row["reflection_synthesis_md"] or "").strip():
        parts.append(synth[:220])
    return "；".join(parts)[:340]


async def coach_review_goal(db: aiosqlite.Connection, payload: GoalCoachRequest) -> GoalCoachResponse:
    """Refine a goal and decompose outcome-oriented wishes into 2-3 controllable lead steps."""
    _, p_name, persona_md = await resolve_persona(db, payload.persona_id)
    u_name, b_name = await load_persona_var_values(db, fallback_bot_name=p_name)
    review_ctx = await _load_brief_review_context(db, payload.target_year)
    raw_title, raw_cat, raw_why = payload.title.strip(), payload.category.strip() or "life", payload.why_note.strip()
    sys_prompt, user_prompt = build_goal_coach_prompts(
        persona_md, target_year=payload.target_year, title=raw_title,
        category=raw_cat, goal_type=payload.goal_type, why_note=raw_why, review_context=review_ctx,
    )
    comment = f"「{raw_title}」是很值得期待的方向！把它拆成每週自己 100% 能掌控的小行動，會更容易穩穩開始。"
    refined_title, refined_why = raw_title, raw_why or f"透過穩定可控的節奏，讓「{raw_title}」自然靠近。"
    steps: list[GoalCoachStep] = [
        GoalCoachStep(title=f"每週安排 1 次「{raw_title[:14]}」專屬行動時段", goal_type="monthly_experiment", category=raw_cat, why_note="先專注在每週固定投入可控時間，不給自己過大結果壓力。", suggested_check_in_days=30),
        GoalCoachStep(title=f"月底回看「{raw_title[:14]}」並微調做法", goal_type="keep_practice", category=raw_cat, why_note="用月度檢視確認哪個小做法最順手，持續優化而非靠意志力硬撐。", suggested_check_in_days=30),
    ]
    try:
        llm = await get_llm_client_for_role(db, "worker")
        resp = await llm.chat(messages=[{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_prompt}], temperature=0.65)
        if parsed := parse_annual_ai_json(resp.content):
            comment = str(parsed.get("coach_comment") or comment).strip()
            refined_title = str(parsed.get("refined_title") or refined_title).strip()[:160]
            refined_why = str(parsed.get("refined_why_note") or refined_why).strip()[:400]
            if parsed_steps := _parse_coach_steps(parsed.get("suggested_steps"), raw_cat):
                steps = parsed_steps
    except (LLMConfigurationError, OSError, ValueError, KeyError) as exc:
        logger.warning("Goal coach LLM unavailable, using deterministic fallback: %s", exc)

    def _r(txt: str) -> str:
        return render_persona_placeholders(txt, user_name=u_name, bot_name=b_name)

    return GoalCoachResponse(
        coach_comment=_r(comment), refined_title=_r(refined_title), refined_why_note=_r(refined_why),
        suggested_steps=[
            GoalCoachStep(title=_r(s.title), goal_type=s.goal_type, category=s.category, why_note=_r(s.why_note), suggested_check_in_days=s.suggested_check_in_days)
            for s in steps
        ],
    )
