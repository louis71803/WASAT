"""Annual review orchestration: AI generation (preserving answers), Q&A save, synthesis, and export."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime

import aiosqlite
from app.agent.persona import ensure_default_persona, resolve_active_persona_id
from app.core.persona_vars import load_persona_var_values, render_persona_placeholders
from app.llm.base import LLMConfigurationError
from app.llm.factory import get_llm_client_for_role
from app.reports.annual_aggregator import aggregate_annual_bundle, build_question_clues
from app.reports.annual_export import render_annual_review_markdown
from app.reports.annual_prompts import (
    build_annual_ai_prompts,
    build_offline_annual_ai_summary,
    build_synthesis_prompts,
    parse_annual_ai_json,
)
from app.reports.annual_questions import get_question_title_map
from app.reports.annual_schemas import (
    AnnualAnswerEntry,
    AnnualReviewExportResponse,
    AnnualReviewListItem,
    AnnualReviewResponse,
)
from app.reports.goals_service import list_review_goals

logger = logging.getLogger("reports.annual")


async def _resolve_persona(
    db: aiosqlite.Connection,
    persona_id: int | None,
) -> tuple[int, str, str]:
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


async def _load_answers_map(db: aiosqlite.Connection, review_id: int) -> dict[str, str]:
    rows = await (
        await db.execute(
            "SELECT question_id, answer_md FROM annual_review_answers WHERE review_id = ? ORDER BY question_id ASC",
            (review_id,),
        )
    ).fetchall()
    return {str(r["question_id"]): str(r["answer_md"] or "") for r in rows if str(r["answer_md"] or "").strip()}


async def _hydrate_review(
    db: aiosqlite.Connection,
    row: aiosqlite.Row,
    *,
    clues_override: dict[str, list[str]] | None = None,
) -> AnnualReviewResponse:
    d = dict(row)
    year = int(d["review_year"])
    stats = json.loads(d["stats_json"] or "{}")
    ai_summary = json.loads(d["ai_summary_json"] or "{}")
    answers = await _load_answers_map(db, int(d["id"]))
    pid = int(d["persona_id"]) if d.get("persona_id") is not None else None
    pname: str | None = None
    if pid is not None:
        p_row = await (await db.execute("SELECT name FROM personas WHERE id = ?", (pid,))).fetchone()
        pname = str(p_row["name"]) if p_row else None

    clues = clues_override if clues_override is not None else build_question_clues(stats, {})
    return AnnualReviewResponse(
        id=int(d["id"]),
        review_year=year,
        start_date=str(d["start_date"]),
        end_date=str(d["end_date"]),
        persona_id=pid,
        persona_name=pname,
        stats=stats,
        ai_summary=ai_summary,
        companion_letter=str(d["companion_letter"] or ""),
        reflection_synthesis_md=str(d["reflection_synthesis_md"] or ""),
        answers=answers,
        answered_count=len(answers),
        question_clues=clues,
        goals_current_year=await list_review_goals(db, target_year=year),
        goals_next_year=await list_review_goals(db, target_year=year + 1),
        generated_at=str(d["generated_at"]),
        updated_at=str(d["updated_at"]),
    )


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
            id=int(r["id"]),
            review_year=int(r["review_year"]),
            start_date=str(r["start_date"]),
            end_date=str(r["end_date"]),
            persona_id=int(r["persona_id"]) if r["persona_id"] is not None else None,
            answered_count=int(r["answered_count"] or 0),
            generated_at=str(r["generated_at"]),
            updated_at=str(r["updated_at"]),
        )
        for r in rows
    ]


async def get_annual_review(db: aiosqlite.Connection, year: int) -> AnnualReviewResponse | None:
    row = await (await db.execute("SELECT * FROM annual_reviews WHERE review_year = ?", (year,))).fetchone()
    return await _hydrate_review(db, row) if row else None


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

    locked_pid, p_name, persona_md = await _resolve_persona(db, persona_id)
    u_name, b_name = await load_persona_var_values(db, fallback_bot_name=p_name)
    stats, memory_ctx, clues = await aggregate_annual_bundle(
        db, year, s_date, e_date, bypass_cache=bypass_cache
    )
    ai_summary, letter = build_offline_annual_ai_summary(year, stats, memory_ctx)
    sys_prompt, user_prompt = build_annual_ai_prompts(year, s_date, e_date, persona_md, stats, memory_ctx)

    try:
        llm = await get_llm_client_for_role(db, "worker")
        resp = await llm.chat(
            messages=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ],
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
            year,
            s_date,
            e_date,
            locked_pid,
            json.dumps(stats, ensure_ascii=False),
            json.dumps(ai_summary, ensure_ascii=False),
            letter,
            now_iso,
            now_iso,
        ),
    )
    await db.commit()
    row = await (await db.execute("SELECT * FROM annual_reviews WHERE review_year = ?", (year,))).fetchone()
    assert row is not None
    return await _hydrate_review(db, row, clues_override=clues)


async def save_annual_answers(
    db: aiosqlite.Connection,
    year: int,
    entries: list[AnnualAnswerEntry],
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
        qid = item.question_id.strip().upper()
        await db.execute(
            """
            INSERT INTO annual_review_answers (review_id, question_id, answer_md, updated_at)
            VALUES (?, ?, ?, datetime('now'))
            ON CONFLICT(review_id, question_id) DO UPDATE SET
                answer_md = excluded.answer_md,
                updated_at = datetime('now')
            """,
            (review_id, qid, item.answer_md.strip()),
        )
    await db.execute("UPDATE annual_reviews SET updated_at = datetime('now') WHERE id = ?", (review_id,))
    await db.commit()
    full_row = await (await db.execute("SELECT * FROM annual_reviews WHERE id = ?", (review_id,))).fetchone()
    assert full_row is not None
    return await _hydrate_review(db, full_row)


async def synthesize_annual_reflections(
    db: aiosqlite.Connection,
    year: int,
    *,
    persona_id: int | None = None,
) -> AnnualReviewResponse:
    """Ask Worker LLM to synthesize recurring themes and next steps from handwritten answers."""
    row = await (await db.execute("SELECT * FROM annual_reviews WHERE review_year = ?", (year,))).fetchone()
    if not row:
        raise KeyError(f"Annual review for {year} not found")
    answers = await _load_answers_map(db, int(row["id"]))
    if not answers:
        raise ValueError("尚未填寫任何自省題目，請先寫下至少一題再提煉線索。")

    title_map = get_question_title_map()
    pairs = [(qid, title_map.get(qid, qid), text) for qid, text in sorted(answers.items())]
    _, p_name, persona_md = await _resolve_persona(db, persona_id or row["persona_id"])
    u_name, b_name = await load_persona_var_values(db, fallback_bot_name=p_name)
    sys_prompt, user_prompt = build_synthesis_prompts(year, persona_md, pairs)

    synthesis_md = (
        f"## ✨ {year} 慢想自省提煉\n\n"
        f"- 你已留下 **{len(pairs)}** 題真實記錄。\n"
        "- 建議從中挑選 1–2 個最有感的關鍵做法，加入下方「跨年目標閉環」並在年中回看日確認進展。"
    )
    try:
        llm = await get_llm_client_for_role(db, "worker")
        resp = await llm.chat(
            messages=[{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_prompt}],
            temperature=0.7,
        )
        if resp.content.strip():
            synthesis_md = resp.content.strip()
    except (LLMConfigurationError, OSError, ValueError, KeyError) as exc:
        logger.warning("Reflection synthesis LLM offline, using fallback: %s", exc)

    synthesis_md = render_persona_placeholders(synthesis_md, user_name=u_name, bot_name=b_name)
    await db.execute(
        "UPDATE annual_reviews SET reflection_synthesis_md = ?, updated_at = datetime('now') WHERE id = ?",
        (synthesis_md, row["id"]),
    )
    await db.commit()
    updated = await (await db.execute("SELECT * FROM annual_reviews WHERE id = ?", (row["id"],))).fetchone()
    assert updated is not None
    return await _hydrate_review(db, updated)


async def export_annual_review_markdown(db: aiosqlite.Connection, year: int) -> AnnualReviewExportResponse:
    """Export complete annual review, companion letter, handwritten Q&A, and goals to Markdown."""
    review = await get_annual_review(db, year)
    if not review:
        raise KeyError(f"Annual review for {year} not found")
    return render_annual_review_markdown(review)
