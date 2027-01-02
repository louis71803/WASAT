"""Core Weekly Review initialization, Worker AI generation, and action facades."""

from __future__ import annotations

import json
import logging
from datetime import date
from typing import Any

import aiosqlite
from app.core.persona_vars import load_persona_var_values, render_persona_placeholders
from app.goals.anchor import build_goal_reflection_anchor
from app.llm.base import LLMConfigurationError
from app.llm.factory import get_llm_client_for_role
from app.reports.annual_hydrate import resolve_persona
from app.reports.annual_prompts import parse_annual_ai_json
from app.reports.weekly_aggregator import (
    aggregate_weekly_snapshot,
    get_user_timezone_name,
    resolve_week_bounds,
)
from app.reports.weekly_apply import (
    apply_goal_proposal as _apply_goal_proposal,
)
from app.reports.weekly_apply import (
    apply_triage_actions as _apply_triage_actions,
)
from app.reports.weekly_apply import (
    parse_ai_goal_proposals,
    parse_ai_triage_proposals,
)
from app.reports.weekly_apply import (
    update_weekly_reflection as _update_weekly_reflection,
)
from app.reports.weekly_prompts import (
    build_fallback_companion_summary,
    build_fallback_goal_proposals,
    build_fallback_triage_proposals,
    build_weekly_review_prompts,
)
from app.reports.weekly_schemas import (
    WeeklyGoalApplyRequest,
    WeeklyGoalProposal,
    WeeklyNextItem,
    WeeklyReflectionUpdateRequest,
    WeeklyReviewListItem,
    WeeklyReviewOut,
    WeeklyStatsBundle,
    WeeklyTriageActionItem,
    WeeklyTriageApplyResponse,
    WeeklyTriageProposal,
)

logger = logging.getLogger("reports.weekly_service")


async def _hydrate_weekly_row(db: aiosqlite.Connection, row: aiosqlite.Row) -> WeeklyReviewOut:
    d = dict(row)
    pid = int(d["persona_id"]) if d.get("persona_id") is not None else None
    pname: str | None = None
    if pid is not None:
        p_row = await (await db.execute("SELECT name FROM personas WHERE id = ?", (pid,))).fetchone()
        pname = str(p_row["name"]) if p_row else None
    return WeeklyReviewOut(
        id=int(d["id"]),
        week_id=str(d["week_id"]),
        start_date=str(d["start_date"]),
        end_date=str(d["end_date"]),
        persona_id=pid,
        persona_name=pname,
        stats=WeeklyStatsBundle(**json.loads(d["stats_json"] or "{}")),
        triage_proposals=[WeeklyTriageProposal(**x) for x in json.loads(d["triage_json"] or "[]")],
        goal_proposals=[WeeklyGoalProposal(**x) for x in json.loads(d["goal_proposals_json"] or "[]")],
        next_week_preview=[WeeklyNextItem(**x) for x in json.loads(d["next_week_preview_json"] or "[]")],
        companion_summary=str(d["companion_summary"] or ""),
        user_reflection=str(d["user_reflection"] or ""),
        created_at=str(d["created_at"]),
        updated_at=str(d["updated_at"]),
    )


async def list_weekly_reviews(db: aiosqlite.Connection, limit: int = 16) -> list[WeeklyReviewListItem]:
    rows = await (
        await db.execute(
            "SELECT id, week_id, start_date, end_date, persona_id, companion_summary, user_reflection, updated_at "
            "FROM weekly_reviews ORDER BY week_id DESC LIMIT ?",
            (limit,),
        )
    ).fetchall()
    return [
        WeeklyReviewListItem(
            id=int(r["id"]),
            week_id=str(r["week_id"]),
            start_date=str(r["start_date"]),
            end_date=str(r["end_date"]),
            persona_id=int(r["persona_id"]) if r["persona_id"] is not None else None,
            has_summary=bool(str(r["companion_summary"] or "").strip()),
            has_reflection=bool(str(r["user_reflection"] or "").strip()),
            updated_at=str(r["updated_at"]),
        )
        for r in rows
    ]


def _merge_live_triage(
    stored: list[dict[str, Any]],
    live_overdue: list[dict[str, Any]],
    today_local: date,
) -> list[WeeklyTriageProposal]:
    live_ids = {int(x["schedule_id"]) for x in live_overdue}
    merged: list[WeeklyTriageProposal] = []
    for raw in stored:
        sid = int(raw.get("schedule_id", 0))
        if raw.get("applied_action") or sid in live_ids:
            merged.append(WeeklyTriageProposal(**raw))
    seen = {p.schedule_id for p in merged}
    for item in build_fallback_triage_proposals(live_overdue, today_local):
        if item.schedule_id not in seen:
            merged.append(item)
    return merged


async def get_or_init_weekly_review(
    db: aiosqlite.Connection,
    week_id: str | None = None,
) -> WeeklyReviewOut:
    """Return existing weekly review with live stats/next-week refresh, or init a 0-LLM baseline."""
    tz_name = await get_user_timezone_name(db)
    cid, start_date, end_date, today_local = resolve_week_bounds(week_id, tz_name)
    stats, overdue, next_preview, _ = await aggregate_weekly_snapshot(
        db, start_date=start_date, end_date=end_date, today_local=today_local
    )
    row = await (await db.execute("SELECT * FROM weekly_reviews WHERE week_id = ?", (cid,))).fetchone()
    if row is not None:
        stored_triage = json.loads(str(row["triage_json"] or "[]"))
        merged_triage = _merge_live_triage(stored_triage, overdue, today_local)
        await db.execute(
            "UPDATE weekly_reviews SET stats_json = ?, triage_json = ?, next_week_preview_json = ?, "
            "updated_at = datetime('now') WHERE id = ?",
            (
                json.dumps(stats, ensure_ascii=False),
                json.dumps([p.model_dump() for p in merged_triage], ensure_ascii=False),
                json.dumps(next_preview, ensure_ascii=False),
                row["id"],
            ),
        )
        await db.commit()
        refreshed = await (await db.execute("SELECT * FROM weekly_reviews WHERE id = ?", (row["id"],))).fetchone()
        assert refreshed is not None
        return await _hydrate_weekly_row(db, refreshed)

    pid, _, _ = await resolve_persona(db, None)
    triage = build_fallback_triage_proposals(overdue, today_local)
    anchor = await build_goal_reflection_anchor(db, date.fromisoformat(end_date).year, max_chars=800)
    goal_props = build_fallback_goal_proposals(stats["active_goals_tree"], anchor.has_reflection_data)
    summary = build_fallback_companion_summary(cid, start_date, end_date, stats, len(overdue), len(next_preview))
    await db.execute(
        """
        INSERT INTO weekly_reviews (
            week_id, start_date, end_date, persona_id, stats_json, triage_json,
            goal_proposals_json, next_week_preview_json, companion_summary, user_reflection,
            created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '', datetime('now'), datetime('now'))
        """,
        (
            cid, start_date, end_date, pid,
            json.dumps(stats, ensure_ascii=False),
            json.dumps([p.model_dump() for p in triage], ensure_ascii=False),
            json.dumps([g.model_dump() for g in goal_props], ensure_ascii=False),
            json.dumps(next_preview, ensure_ascii=False),
            summary,
        ),
    )
    await db.commit()
    created = await (await db.execute("SELECT * FROM weekly_reviews WHERE week_id = ?", (cid,))).fetchone()
    assert created is not None
    return await _hydrate_weekly_row(db, created)


async def generate_weekly_review(
    db: aiosqlite.Connection,
    week_id: str | None = None,
    *,
    persona_id: int | None = None,
) -> WeeklyReviewOut:
    """Refresh stats + Worker LLM triage/goal proposals/summary while preserving user_reflection."""
    tz_name = await get_user_timezone_name(db)
    cid, start_date, end_date, today_local = resolve_week_bounds(week_id, tz_name)
    stats, overdue, next_preview, clues = await aggregate_weekly_snapshot(
        db, start_date=start_date, end_date=end_date, today_local=today_local
    )
    existing = await (await db.execute("SELECT * FROM weekly_reviews WHERE week_id = ?", (cid,))).fetchone()
    preserved_reflection = str(existing["user_reflection"] or "") if existing else ""

    pid, p_name, persona_md = await resolve_persona(db, persona_id or (existing["persona_id"] if existing else None))
    u_name, b_name = await load_persona_var_values(db, fallback_bot_name=p_name)
    anchor = await build_goal_reflection_anchor(db, date.fromisoformat(end_date).year, max_chars=2400)

    triage = build_fallback_triage_proposals(overdue, today_local)
    goal_props = build_fallback_goal_proposals(stats["active_goals_tree"], anchor.has_reflection_data)
    summary = build_fallback_companion_summary(cid, start_date, end_date, stats, len(overdue), len(next_preview))

    sys_prompt, user_prompt = build_weekly_review_prompts(
        week_id=cid, start_date=start_date, end_date=end_date, persona_md=persona_md,
        stats=stats, overdue_items=overdue, next_preview=next_preview,
        clues=clues, reflection_anchor_md=anchor.summary_markdown,
    )
    try:
        llm = await get_llm_client_for_role(db, "worker")
        resp = await llm.chat(
            messages=[{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_prompt}],
            temperature=0.65,
        )
        if parsed := parse_annual_ai_json(resp.content):
            if isinstance(parsed.get("companion_summary"), str) and parsed["companion_summary"].strip():
                summary = render_persona_placeholders(parsed["companion_summary"].strip(), user_name=u_name, bot_name=b_name)
            if ai_triage := parse_ai_triage_proposals(parsed.get("triage_proposals"), overdue):
                triage = ai_triage
            if ai_goals := parse_ai_goal_proposals(parsed.get("goal_proposals")):
                goal_props = ai_goals
    except (LLMConfigurationError, OSError, ValueError, KeyError) as exc:
        logger.warning("Weekly review Worker LLM offline, using deterministic fallback: %s", exc)

    await db.execute(
        """
        INSERT INTO weekly_reviews (
            week_id, start_date, end_date, persona_id, stats_json, triage_json,
            goal_proposals_json, next_week_preview_json, companion_summary, user_reflection,
            created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'), datetime('now'))
        ON CONFLICT(week_id) DO UPDATE SET
            persona_id = excluded.persona_id,
            stats_json = excluded.stats_json,
            triage_json = excluded.triage_json,
            goal_proposals_json = excluded.goal_proposals_json,
            next_week_preview_json = excluded.next_week_preview_json,
            companion_summary = excluded.companion_summary,
            updated_at = datetime('now')
        """,
        (
            cid, start_date, end_date, pid,
            json.dumps(stats, ensure_ascii=False),
            json.dumps([p.model_dump() for p in triage], ensure_ascii=False),
            json.dumps([g.model_dump() for g in goal_props], ensure_ascii=False),
            json.dumps(next_preview, ensure_ascii=False),
            summary, preserved_reflection,
        ),
    )
    await db.commit()
    row = await (await db.execute("SELECT * FROM weekly_reviews WHERE week_id = ?", (cid,))).fetchone()
    assert row is not None
    return await _hydrate_weekly_row(db, row)


async def apply_triage_actions(
    db: aiosqlite.Connection, week_id: str, actions: list[WeeklyTriageActionItem]
) -> WeeklyTriageApplyResponse:
    return await _apply_triage_actions(db, week_id, actions, loader=get_or_init_weekly_review)


async def apply_goal_proposal(
    db: aiosqlite.Connection, week_id: str, payload: WeeklyGoalApplyRequest
) -> WeeklyReviewOut:
    return await _apply_goal_proposal(db, week_id, payload, loader=get_or_init_weekly_review)


async def update_weekly_reflection(
    db: aiosqlite.Connection, week_id: str, payload: WeeklyReflectionUpdateRequest
) -> WeeklyReviewOut:
    return await _update_weekly_reflection(db, week_id, payload, loader=get_or_init_weekly_review)
