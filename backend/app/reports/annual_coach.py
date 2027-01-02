"""Annual reflection Q&A persistence, structured synthesis, and nested Goal Coach service."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any

import aiosqlite
from app.core.persona_vars import load_persona_var_values, render_persona_placeholders
from app.goals.anchor import build_goal_reflection_anchor
from app.goals.constants import GOAL_NATURES, LIFE_DOMAINS, infer_life_domain
from app.llm.base import LLMConfigurationError
from app.llm.factory import get_llm_client_for_role
from app.reports.annual_hydrate import (
    VALID_GOAL_TYPES,
    hydrate_review,
    load_answers_map,
    parse_action_suggestions,
    resolve_persona,
)
from app.reports.annual_prompts import build_synthesis_prompts, parse_annual_ai_json
from app.reports.annual_questions import get_question_title_map
from app.reports.annual_schemas import (
    ActionSuggestionItem,
    AnnualAnswerEntry,
    AnnualReviewResponse,
    GoalCoachChildSuggestion,
    GoalCoachParentSuggestion,
    GoalCoachRequest,
    GoalCoachResponse,
    GoalCoachStep,
)
from app.reports.goal_coach_prompts import build_goal_coach_prompts

logger = logging.getLogger("reports.annual_coach")


def _parse_coach_children(raw_items: Any) -> list[GoalCoachChildSuggestion]:
    if not isinstance(raw_items, list):
        return []
    children: list[GoalCoachChildSuggestion] = []
    for item in raw_items[:3]:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()[:120]
        if not title:
            continue
        gtype = str(item.get("goal_type") or "monthly_experiment").strip()
        gnat = str(item.get("goal_nature") or "milestone").strip()
        raw_days = item.get("suggested_check_in_days", 30)
        days = int(raw_days) if isinstance(raw_days, int) and 7 <= raw_days <= 365 else 30
        raw_tgt = item.get("progress_target", 1)
        p_tgt = int(raw_tgt) if isinstance(raw_tgt, int) and 1 <= raw_tgt <= 100000 else 1
        children.append(
            GoalCoachChildSuggestion(
                title=title,
                goal_nature=gnat if gnat in GOAL_NATURES else "milestone",  # type: ignore[arg-type]
                goal_type=gtype if gtype in VALID_GOAL_TYPES else "monthly_experiment",  # type: ignore[arg-type]
                why_note=str(item.get("why_note") or "").strip()[:240],
                progress_target=p_tgt,
                suggested_check_in_days=days,
            )
        )
    return children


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


async def coach_review_goal(db: aiosqlite.Connection, payload: GoalCoachRequest) -> GoalCoachResponse:
    """Refine a goal into 1 North Star parent + 1..3 nested controllable child actions."""
    _, p_name, persona_md = await resolve_persona(db, payload.persona_id)
    u_name, b_name = await load_persona_var_values(db, fallback_bot_name=p_name)
    anchor = await build_goal_reflection_anchor(db, payload.target_year, max_chars=1600)
    raw_title = payload.title.strip()
    raw_cat = payload.category.strip() or "life"
    raw_domain = payload.life_domain or infer_life_domain(raw_cat)
    raw_why = payload.why_note.strip()
    sys_prompt, user_prompt = build_goal_coach_prompts(
        persona_md, target_year=payload.target_year, title=raw_title, category=raw_cat,
        goal_type=payload.goal_type, why_note=raw_why, life_domain=raw_domain,
        review_context=anchor.summary_markdown if anchor.has_reflection_data else "",
    )
    comment = f"「{raw_title}」是很棒的年度方向！先聚焦成 1 個母目標，底下再掛 2 個自己能掌控的小行動就不會有壓迫感。"
    parent = GoalCoachParentSuggestion(
        title=raw_title,
        why_note=raw_why or f"透過穩定可控的節奏，讓「{raw_title}」自然靠近。",
        life_domain=raw_domain,  # type: ignore[arg-type]
        goal_nature="milestone",
    )
    children: list[GoalCoachChildSuggestion] = [
        GoalCoachChildSuggestion(
            title=f"每週投入 1 次「{raw_title[:14]}」專屬時段",
            goal_nature="habit", goal_type="keep_practice",
            why_note="先用穩定節奏建立可控輸入，不給自己過大結果壓力。",
            progress_target=1, suggested_check_in_days=30,
        ),
        GoalCoachChildSuggestion(
            title=f"完成「{raw_title[:14]}」第一階段檢核並調整做法",
            goal_nature="exploration", goal_type="monthly_experiment",
            why_note="透過小實驗檢視哪個做法最順手，持續微調。",
            progress_target=3, suggested_check_in_days=30,
        ),
    ]
    try:
        llm = await get_llm_client_for_role(db, "worker")
        resp = await llm.chat(
            messages=[{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_prompt}],
            temperature=0.65,
        )
        if parsed := parse_annual_ai_json(resp.content):
            comment = str(parsed.get("coach_comment") or comment).strip()
            raw_parent = parsed.get("parent_suggestion")
            if isinstance(raw_parent, dict):
                p_dom = str(raw_parent.get("life_domain") or raw_domain).strip()
                p_nat = str(raw_parent.get("goal_nature") or "milestone").strip()
                parent = GoalCoachParentSuggestion(
                    title=str(raw_parent.get("title") or parent.title).strip()[:160],
                    why_note=str(raw_parent.get("why_note") or parent.why_note).strip()[:400],
                    life_domain=p_dom if p_dom in LIFE_DOMAINS else raw_domain,  # type: ignore[arg-type]
                    goal_nature=p_nat if p_nat in GOAL_NATURES else "milestone",  # type: ignore[arg-type]
                )
            elif parsed.get("refined_title"):
                parent = parent.model_copy(
                    update={
                        "title": str(parsed.get("refined_title")).strip()[:160],
                        "why_note": str(parsed.get("refined_why_note") or parent.why_note).strip()[:400],
                    }
                )
            raw_children = parsed.get("suggested_children") or parsed.get("suggested_steps")
            if parsed_children := _parse_coach_children(raw_children):
                children = parsed_children
    except (LLMConfigurationError, OSError, ValueError, KeyError) as exc:
        logger.warning("Goal coach LLM unavailable, using deterministic fallback: %s", exc)

    def _r(txt: str) -> str:
        return render_persona_placeholders(txt, user_name=u_name, bot_name=b_name)

    rendered_parent = parent.model_copy(update={"title": _r(parent.title), "why_note": _r(parent.why_note)})
    rendered_children = [
        c.model_copy(update={"title": _r(c.title), "why_note": _r(c.why_note)}) for c in children
    ]
    compat_steps = [
        GoalCoachStep(
            title=c.title[:80], goal_type=c.goal_type, goal_nature=c.goal_nature,
            category=raw_cat, why_note=c.why_note, progress_target=c.progress_target,
            suggested_check_in_days=c.suggested_check_in_days,
        )
        for c in rendered_children
    ]
    return GoalCoachResponse(
        coach_comment=_r(comment),
        refined_title=rendered_parent.title,
        refined_why_note=rendered_parent.why_note,
        suggested_steps=compat_steps,
        parent_suggestion=rendered_parent,
        suggested_children=rendered_children,
    )
