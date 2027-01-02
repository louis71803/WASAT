"""Canonical slow-think reflection + companion letter + goal tree anchor builder."""

from __future__ import annotations

import json

import aiosqlite

from app.goals.constants import (
    ANNUAL_QUESTION_TITLES,
    GOAL_NATURE_LABELS,
    LIFE_DOMAIN_LABELS,
)
from app.goals.schemas import GoalReflectionAnchorOut, ReviewGoalOut
from app.goals.service import list_goals_tree


def _clip(text: str, limit: int) -> str:
    cleaned = (text or "").strip()
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: max(0, limit - 1)].rstrip() + "…"


async def _find_source_annual_review(
    db: aiosqlite.Connection,
    target_year: int,
) -> aiosqlite.Row | None:
    """Locate the primary reflection source review (preferring target_year - 1 cross-year review)."""
    for candidate_year in (target_year - 1, target_year):
        row = await (
            await db.execute(
                "SELECT id, review_year, companion_letter, reflection_synthesis_md FROM annual_reviews WHERE review_year = ?",
                (candidate_year,),
            )
        ).fetchone()
        if not row:
            continue
        ans_cnt_row = await (
            await db.execute(
                "SELECT COUNT(*) AS cnt FROM annual_review_answers WHERE review_id = ? AND TRIM(answer_md) != ''",
                (row["id"],),
            )
        ).fetchone()
        has_content = (
            (ans_cnt_row and int(ans_cnt_row["cnt"]) > 0)
            or bool(str(row["companion_letter"] or "").strip())
            or bool(str(row["reflection_synthesis_md"] or "").strip())
        )
        if has_content:
            return row

    # Fallback: latest annual review that contains answers, companion letter, or synthesis.
    fallback = await (
        await db.execute(
            """
            SELECT ar.id, ar.review_year, ar.companion_letter, ar.reflection_synthesis_md
            FROM annual_reviews ar
            WHERE TRIM(COALESCE(ar.companion_letter, '')) != ''
               OR TRIM(COALESCE(ar.reflection_synthesis_md, '')) != ''
               OR EXISTS (
                    SELECT 1 FROM annual_review_answers a
                    WHERE a.review_id = ar.id AND TRIM(COALESCE(a.answer_md, '')) != ''
               )
            ORDER BY ar.review_year DESC
            LIMIT 1
            """
        )
    ).fetchone()
    return fallback


async def _load_latest_monthly_reflection(db: aiosqlite.Connection, target_year: int) -> str:
    row = await (
        await db.execute(
            """
            SELECT report_month, reflection_json
            FROM monthly_reports
            WHERE report_month LIKE ? OR report_month LIKE ?
            ORDER BY report_month DESC
            LIMIT 1
            """,
            (f"{target_year}-%", f"{target_year - 1}-%"),
        )
    ).fetchone()
    if not row or not row["reflection_json"]:
        return ""
    try:
        data = json.loads(str(row["reflection_json"]))
    except json.JSONDecodeError:
        return ""
    if not isinstance(data, dict):
        return ""
    parts: list[str] = []
    for key, label in (
        ("adjustments", "修正方向"),
        ("highlights", "亮點"),
        ("blockers", "卡關歸因"),
        ("notes", "備註"),
    ):
        val = data.get(key)
        if isinstance(val, str) and val.strip():
            parts.append(f"{label}：{_clip(val, 160)}")
        elif isinstance(val, list) and val:
            joined = "、".join(str(x).strip() for x in val[:3] if str(x).strip())
            if joined:
                parts.append(f"{label}：{_clip(joined, 160)}")
    if not parts:
        return ""
    return f"### 近期月度回顧歸因（{row['report_month']}）\n" + "\n".join(f"- {p}" for p in parts)


def _format_goal_tree_md(roots: list[ReviewGoalOut], target_year: int) -> str:
    if not roots:
        return f"### {target_year} 現行目標樹\n（目前尚未建立任何 {target_year} 年度目標）"
    lines = [f"### {target_year} 現行母子目標樹"]
    for root in roots:
        dom = LIFE_DOMAIN_LABELS.get(root.life_domain, root.life_domain)
        nat = GOAL_NATURE_LABELS.get(root.goal_nature, root.goal_nature)
        prog = f" [{root.progress_current}/{root.progress_target}]" if root.progress_target > 1 else ""
        why = f" — {_clip(root.why_note, 80)}" if root.why_note else ""
        lines.append(f"- [#{root.id} 母目標 | {dom} | {nat} | {root.status}{prog}] {root.title}{why}")
        for child in root.children:
            cnat = GOAL_NATURE_LABELS.get(child.goal_nature, child.goal_nature)
            cprog = f" [{child.progress_current}/{child.progress_target}]" if child.progress_target > 1 else ""
            chk = f" (回看 {child.check_in_date})" if child.check_in_date else ""
            lines.append(f"  - [#{child.id} 子行動 | {cnat} | {child.status}{cprog}]{chk} {child.title}")
    return "\n".join(lines)


async def build_goal_reflection_anchor(
    db: aiosqlite.Connection,
    target_year: int,
    max_chars: int = 6500,
) -> GoalReflectionAnchorOut:
    """Assemble budgeted reflection anchor (slow-think answers + letter + monthly + goal tree)."""
    review = await _find_source_annual_review(db, target_year)
    answers_rows: list[aiosqlite.Row] = []
    source_year: int | None = None
    letter = ""
    synthesis = ""

    if review is not None:
        source_year = int(review["review_year"])
        letter = str(review["companion_letter"] or "").strip()
        synthesis = str(review["reflection_synthesis_md"] or "").strip()
        answers_rows = list(
            await (
                await db.execute(
                    """
                    SELECT question_id, answer_md
                    FROM annual_review_answers
                    WHERE review_id = ? AND TRIM(COALESCE(answer_md, '')) != ''
                    ORDER BY question_id ASC
                    """,
                    (review["id"],),
                )
            ).fetchall()
        )

    roots = await list_goals_tree(db, target_year=target_year)
    total_goals = sum(1 + len(r.children) for r in roots)
    monthly_md = await _load_latest_monthly_reflection(db, target_year)

    has_reflection = bool(answers_rows or letter or synthesis)
    sections: list[str] = []

    if has_reflection and source_year is not None:
        sections.append(f"## 目標慢想錨點（對應 {target_year} 目標，來源：{source_year} 年度回顧）")
        if answers_rows:
            ans_budget = max(1200, int(max_chars * 0.42))
            per_ans = max(120, ans_budget // max(1, len(answers_rows)))
            ans_lines = [f"### 第二層：慢想自省工作坊親筆回答（共 {len(answers_rows)} 題）"]
            for row in answers_rows:
                qid = str(row["question_id"]).strip().upper()
                qtitle = ANNUAL_QUESTION_TITLES.get(qid, qid)
                ans_lines.append(f"- **{qid} {qtitle}**：{_clip(str(row['answer_md']), per_ans)}")
            sections.append(_clip("\n".join(ans_lines), ans_budget))
        if synthesis:
            sections.append(
                "### 自省核心線索提煉\n" + _clip(synthesis, max(600, int(max_chars * 0.22)))
            )
        if letter:
            sections.append(
                "### 年度總結信\n" + _clip(letter, max(600, int(max_chars * 0.20)))
            )
    else:
        sections.append(
            f"## 目標慢想錨點（{target_year} 年度）\n"
            "目前資料庫中尚未找到對應的年度慢想自省作答或年度總結信，請尊重使用者當下對談表達的初衷與能量狀態。"
        )

    if monthly_md:
        sections.append(_clip(monthly_md, 500))

    goal_tree_md = _format_goal_tree_md(roots, target_year)
    sections.append(_clip(goal_tree_md, max(800, int(max_chars * 0.28))))

    combined = _clip("\n\n".join(sections), max_chars)
    return GoalReflectionAnchorOut(
        target_year=target_year,
        source_review_year=source_year,
        has_reflection_data=has_reflection,
        answers_count=len(answers_rows),
        has_companion_letter=bool(letter),
        has_reflection_synthesis=bool(synthesis),
        goals_count=total_goals,
        summary_markdown=combined,
    )
