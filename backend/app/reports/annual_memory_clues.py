"""Read-only SQL pyramid memory loader and 0-token factual clue builder for Annual Reviews."""

from __future__ import annotations

import json
from typing import Any

import aiosqlite


async def load_pyramid_memory_context(
    db: aiosqlite.Connection,
    year: int,
    start_date: str,
    end_date: str,
) -> dict[str, Any]:
    """Read-only SQL pyramid memory loader (ZERO import of memory_consolidation module)."""
    mr_rows = await (
        await db.execute(
            """
            SELECT report_month, substr(summary_md, 1, 220) AS brief, reflection_json
            FROM monthly_reports
            WHERE report_month BETWEEN ? AND ?
            ORDER BY report_month ASC
            """,
            (start_date[:7], end_date[:7]),
        )
    ).fetchall()
    monthly_notes: list[dict[str, Any]] = []
    for r in mr_rows:
        refl = None
        if r["reflection_json"]:
            try:
                refl = json.loads(str(r["reflection_json"]))
            except json.JSONDecodeError:
                refl = None
        monthly_notes.append(
            {"month": str(r["report_month"]), "brief": str(r["brief"] or ""), "reflection": refl}
        )

    brief_row = await (
        await db.execute("SELECT brief_md FROM memory_briefs ORDER BY id DESC LIMIT 1")
    ).fetchone()
    fact_rows = await (
        await db.execute(
            "SELECT category, fact_key, fact_value FROM user_profile_facts WHERE status = 'active' ORDER BY updated_at DESC LIMIT 20"
        )
    ).fetchall()
    people_rows = await (
        await db.execute(
            "SELECT name, relationship, summary FROM people_entities ORDER BY updated_at DESC LIMIT 12"
        )
    ).fetchall()
    loop_rows = await (
        await db.execute(
            """
            SELECT title, category, status, resolution_note, substr(created_at, 1, 10) AS created_day
            FROM open_loops
            WHERE substr(created_at, 1, 10) BETWEEN ? AND ?
            ORDER BY created_at DESC LIMIT 15
            """,
            (start_date, end_date),
        )
    ).fetchall()
    goal_rows = await (
        await db.execute(
            "SELECT id, title, category, goal_type, status, miss_reason, reflection_note FROM review_goals WHERE target_year = ? ORDER BY id ASC",
            (year,),
        )
    ).fetchall()

    return {
        "monthly_reports": monthly_notes,
        "latest_brief": str(brief_row["brief_md"])[:500] if brief_row else "",
        "profile_facts": [f"[{r['category']}] {r['fact_key']}: {r['fact_value']}" for r in fact_rows],
        "people": [
            {"name": str(r["name"]), "relationship": str(r["relationship"]), "summary": str(r["summary"])}
            for r in people_rows
        ],
        "open_loops": [dict(r) for r in loop_rows],
        "year_goals": [dict(r) for r in goal_rows],
    }


def build_question_clues(stats: dict[str, Any], memory_ctx: dict[str, Any]) -> dict[str, list[str]]:
    """Build deterministic 0-token factual clues for each of the 6 reflection question groups."""
    focus = stats.get("focus", {})
    habits = stats.get("habits", {})
    diary = stats.get("diary", {})
    fin = stats.get("finance", {})
    cons = fin.get("consolidated") or {}
    cats = stats.get("schedules", {}).get("categories", [])

    q_samples = diary.get("quarterly_samples") or {}
    turning = [
        f"{q} 代表日記：{items[0]['title'] or items[0]['snippet'][:24]}"
        for q, items in sorted(q_samples.items())
        if items
    ]
    if memory_ctx.get("open_loops"):
        turning.append("曾惦記的事項：" + "、".join(str(x["title"]) for x in memory_ctx["open_loops"][:4]))

    energy = [
        f"全年習慣活躍 {habits.get('active_days', 0)} 天，最長連續 {habits.get('longest_streak', 0)} 天",
        f"日記心情記錄共 {diary.get('total_entries', 0)} 篇",
    ]
    work = [f"累計番茄鐘專注 {focus.get('total_hours', 0)} 小時（{focus.get('total_sessions', 0)} 次）"]
    if cats:
        work.append("主要行程分類：" + "、".join(f"{c['category']}({c['pct']}%)" for c in cats[:3]))

    people_list = memory_ctx.get("people") or []
    relations = (
        ["常出現的人物：" + "、".join(f"{p['name']}({p['relationship'] or '連結'})" for p in people_list[:5])]
        if people_list
        else ["目前尚未記錄常互動人物，可直接寫下今年想感謝的人。"]
    )

    fin_clues: list[str] = []
    if fin.get("firefly_available") and cons:
        bc = cons.get("base_currency", "TWD")
        fin_clues.append(
            f"折合 {bc} 全年總收入 {cons.get('total_income_base', 0):,.0f}、總支出 {cons.get('total_spent_base', 0):,.0f}"
        )
        top_c = fin.get("top_categories_base") or []
        if top_c:
            fin_clues.append("前幾大支出：" + "、".join(f"{c['name']}({c['pct']}%)" for c in top_c[:3]))
    else:
        fin_clues.append("Firefly III 未連線或暫無帳務數據。")

    goals = memory_ctx.get("year_goals") or []
    next_sys = (
        [f"今年設定了 {len(goals)} 項目標，其中 {sum(1 for g in goals if g.get('status') == 'completed')} 項已完成"]
        if goals
        else ["今年尚未設定跨年目標，正好可以從明年挑選 1–3 個輕量方向。"]
    )
    return {
        "turning_points": turning[:4],
        "energy_rhythm": energy,
        "work_growth": work,
        "relationships": relations,
        "finance_resources": fin_clues,
        "next_year_system": next_sys,
    }
