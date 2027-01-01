"""Annual review core orchestration: listing, AI generation (preserving answers), and export."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime

import aiosqlite
from app.core.persona_vars import load_persona_var_values, render_persona_placeholders
from app.llm.base import LLMConfigurationError
from app.llm.factory import get_llm_client_for_role
from app.reports.annual_aggregator import aggregate_annual_bundle
from app.reports.annual_coach import (
    coach_review_goal,
    save_annual_answers,
    synthesize_annual_reflections,
)
from app.reports.annual_export import render_annual_review_markdown
from app.reports.annual_hydrate import (
    hydrate_review,
    render_nested_placeholders,
    resolve_persona,
)
from app.reports.annual_prompts import (
    build_annual_ai_prompts,
    build_offline_annual_ai_summary,
    parse_annual_ai_json,
)
from app.reports.annual_schemas import (
    AnnualReviewExportResponse,
    AnnualReviewListItem,
    AnnualReviewResponse,
)

logger = logging.getLogger("reports.annual")

__all__ = [
    "coach_review_goal",
    "export_annual_review_markdown",
    "generate_annual_review",
    "get_annual_review",
    "list_annual_reviews",
    "save_annual_answers",
    "synthesize_annual_reflections",
]


async def list_annual_reviews(db: aiosqlite.Connection) -> list[AnnualReviewListItem]:
    rows = await (
        await db.execute(
            """
            SELECT ar.*, (
                SELECT COUNT(*) FROM annual_review_answers a
                WHERE a.review_id = ar.id AND TRIM(a.answer_md) != ''
            ) AS answered_count
            FROM annual_reviews ar
            ORDER BY ar.review_year DESC
            """
        )
    ).fetchall()
    return [
        AnnualReviewListItem(
            id=int(r["id"]), review_year=int(r["review_year"]),
            start_date=str(r["start_date"]), end_date=str(r["end_date"]),
            persona_id=int(r["persona_id"]) if r["persona_id"] is not None else None,
            answered_count=int(r["answered_count"] or 0),
            generated_at=str(r["generated_at"]), updated_at=str(r["updated_at"]),
        )
        for r in rows
    ]


async def get_annual_review(db: aiosqlite.Connection, year: int) -> AnnualReviewResponse | None:
    row = await (await db.execute("SELECT * FROM annual_reviews WHERE review_year = ?", (year,))).fetchone()
    return await hydrate_review(db, row) if row else None


async def generate_annual_review(
    db: aiosqlite.Connection,
    year: int,
    *,
    start_date: str | None = None,
    end_date: str | None = None,
    persona_id: int | None = None,
    bypass_cache: bool = False,
) -> AnnualReviewResponse:
    """Generate/refresh AI annual review while strictly preserving handwritten answers & synthesis."""
    s_date = start_date or f"{year}-01-01"
    e_date = end_date or f"{year}-12-31"
    if s_date > e_date:
        raise ValueError("start_date must be <= end_date")

    existing_row = await (
        await db.execute("SELECT ai_summary_json FROM annual_reviews WHERE review_year = ?", (year,))
    ).fetchone()
    preserved_actions = None
    if existing_row and existing_row["ai_summary_json"]:
        try:
            preserved_actions = json.loads(str(existing_row["ai_summary_json"])).get("reflection_action_suggestions")
        except json.JSONDecodeError:
            preserved_actions = None

    locked_pid, p_name, persona_md = await resolve_persona(db, persona_id)
    u_name, b_name = await load_persona_var_values(db, fallback_bot_name=p_name)
    stats, memory_ctx, clues = await aggregate_annual_bundle(
        db, year, s_date, e_date, bypass_cache=bypass_cache
    )
    ai_summary, letter = build_offline_annual_ai_summary(year, stats, memory_ctx)
    sys_prompt, user_prompt = build_annual_ai_prompts(year, s_date, e_date, persona_md, stats, memory_ctx)

    try:
        llm = await get_llm_client_for_role(db, "worker")
        resp = await llm.chat(
            messages=[{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_prompt}],
            temperature=0.65,
        )
        parsed = parse_annual_ai_json(resp.content)
        if parsed is not None:
            parsed_letter = str(parsed.pop("companion_letter", "") or "").strip()
            ai_summary = {**ai_summary, **parsed}
            if parsed_letter:
                letter = parsed_letter
    except (LLMConfigurationError, OSError, ValueError, KeyError) as exc:
        logger.warning("Annual review LLM unavailable, using deterministic fallback: %s", exc)

    if preserved_actions is not None and "reflection_action_suggestions" not in ai_summary:
        ai_summary["reflection_action_suggestions"] = preserved_actions

    ai_summary = render_nested_placeholders(ai_summary, user_name=u_name, bot_name=b_name)
    letter = render_persona_placeholders(letter, user_name=u_name, bot_name=b_name)
    now_iso = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
    await db.execute(
        """
        INSERT INTO annual_reviews (
            review_year, start_date, end_date, persona_id,
            stats_json, ai_summary_json, companion_letter,
            generated_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(review_year) DO UPDATE SET
            start_date = excluded.start_date,
            end_date = excluded.end_date,
            persona_id = excluded.persona_id,
            stats_json = excluded.stats_json,
            ai_summary_json = excluded.ai_summary_json,
            companion_letter = excluded.companion_letter,
            generated_at = excluded.generated_at,
            updated_at = excluded.updated_at
        """,
        (
            year, s_date, e_date, locked_pid,
            json.dumps(stats, ensure_ascii=False),
            json.dumps(ai_summary, ensure_ascii=False),
            letter, now_iso, now_iso,
        ),
    )
    await db.commit()
    row = await (await db.execute("SELECT * FROM annual_reviews WHERE review_year = ?", (year,))).fetchone()
    assert row is not None
    return await hydrate_review(db, row, clues_override=clues)


async def export_annual_review_markdown(db: aiosqlite.Connection, year: int) -> AnnualReviewExportResponse:
    """Export complete annual review, companion letter, handwritten Q&A, and goals to Markdown."""
    review = await get_annual_review(db, year)
    if not review:
        raise KeyError(f"Annual review for {year} not found")
    return render_annual_review_markdown(review)
