"""Core Review Goals CRUD and strict 2-level parent-child tree validation."""

from __future__ import annotations

import aiosqlite

from app.goals.constants import (
    LIFE_DOMAIN_TO_CATEGORY,
    infer_goal_nature,
    infer_life_domain,
)
from app.goals.mapping import append_adjustment_log, nest_goals_tree, row_to_goal
from app.goals.schemas import (
    GoalBatchTreeCreate,
    ReviewGoalCreate,
    ReviewGoalOut,
    ReviewGoalUpdate,
)

__all__ = [
    "append_adjustment_log",
    "create_goal",
    "create_goal_tree",
    "delete_goal",
    "get_goal",
    "list_goals",
    "list_goals_tree",
    "nest_goals_tree",
    "row_to_goal",
    "update_goal",
]


async def _validate_parent_assignment(
    db: aiosqlite.Connection,
    *,
    parent_goal_id: int | None,
    target_year: int,
    self_goal_id: int | None = None,
) -> None:
    """Enforce strict 2-level tree invariants (no self-parent, no 3rd level, no re-parenting parents)."""
    if parent_goal_id is None:
        return
    if self_goal_id is not None and parent_goal_id == self_goal_id:
        raise ValueError("目標不能將自己設為母目標。")
    parent = await (
        await db.execute("SELECT id, target_year, parent_goal_id FROM review_goals WHERE id = ?", (parent_goal_id,))
    ).fetchone()
    if not parent:
        raise ValueError(f"找不到指定的母目標 (id={parent_goal_id})。")
    if parent["parent_goal_id"] is not None:
        raise ValueError("目標樹最多僅支援兩層（母目標 → 子行動），不能掛在子行動底下。")
    if int(parent["target_year"]) != int(target_year):
        raise ValueError("子行動必須與母目標屬於相同年度。")
    if self_goal_id is not None:
        has_child = await (
            await db.execute("SELECT 1 FROM review_goals WHERE parent_goal_id = ? LIMIT 1", (self_goal_id,))
        ).fetchone()
        if has_child:
            raise ValueError("此目標底下已有子行動，無法再歸屬到其他母目標底下。")


async def list_goals(
    db: aiosqlite.Connection,
    *,
    target_year: int | None = None,
    life_domain: str | None = None,
    goal_nature: str | None = None,
    status: str | None = None,
) -> list[ReviewGoalOut]:
    """List flat review goals with optional filters."""
    clauses: list[str] = []
    params: list[object] = []
    if target_year is not None:
        clauses.append("target_year = ?")
        params.append(target_year)
    if life_domain:
        clauses.append("life_domain = ?")
        params.append(life_domain)
    if goal_nature:
        clauses.append("goal_nature = ?")
        params.append(goal_nature)
    if status:
        clauses.append("status = ?")
        params.append(status)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    order = "ORDER BY id ASC" if target_year is not None else "ORDER BY target_year DESC, id ASC"
    rows = await (await db.execute(f"SELECT * FROM review_goals {where} {order}", params)).fetchall()
    return [row_to_goal(r) for r in rows]


async def list_goals_tree(
    db: aiosqlite.Connection,
    *,
    target_year: int | None = None,
    life_domain: str | None = None,
    goal_nature: str | None = None,
    status: str | None = None,
) -> list[ReviewGoalOut]:
    """List goals grouped as parent -> children tree."""
    flat = await list_goals(
        db, target_year=target_year, life_domain=life_domain, goal_nature=goal_nature, status=status
    )
    return nest_goals_tree(flat)


async def get_goal(db: aiosqlite.Connection, goal_id: int) -> ReviewGoalOut | None:
    row = await (await db.execute("SELECT * FROM review_goals WHERE id = ?", (goal_id,))).fetchone()
    return row_to_goal(row) if row else None


async def create_goal(
    db: aiosqlite.Connection,
    payload: ReviewGoalCreate,
    *,
    actor: str = "user",
    reason: str = "",
    anchor_ref: str = "",
) -> ReviewGoalOut:
    """Create a top-level goal or a child action under a valid top-level parent."""
    await _validate_parent_assignment(
        db, parent_goal_id=payload.parent_goal_id, target_year=payload.target_year
    )
    life_domain = payload.life_domain or infer_life_domain(payload.category)
    category = (payload.category or "").strip() or LIFE_DOMAIN_TO_CATEGORY.get(life_domain, "life")
    goal_nature = payload.goal_nature or infer_goal_nature(payload.goal_type)
    adj_json = (
        append_adjustment_log("[]", actor=actor, action="create", reason=reason, anchor_ref=anchor_ref)
        if reason.strip()
        else "[]"
    )
    p_cur = max(0, payload.progress_current)
    p_tgt = max(1, payload.progress_target)
    if payload.status == "completed" and p_cur < p_tgt:
        p_cur = p_tgt

    cur = await db.execute(
        """
        INSERT INTO review_goals (
            target_year, parent_goal_id, title, category, life_domain, goal_type, goal_nature,
            why_note, check_in_date, status, miss_reason, reflection_note,
            progress_current, progress_target, adjustment_log_json, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'), datetime('now'))
        """,
        (
            payload.target_year, payload.parent_goal_id, payload.title.strip(), category,
            life_domain, payload.goal_type, goal_nature, payload.why_note.strip(),
            payload.check_in_date, payload.status, payload.miss_reason,
            payload.reflection_note.strip(), p_cur, p_tgt, adj_json,
        ),
    )
    await db.commit()
    created = await get_goal(db, int(cur.lastrowid or 1))
    assert created is not None
    return created


async def update_goal(
    db: aiosqlite.Connection,
    goal_id: int,
    payload: ReviewGoalUpdate,
    *,
    actor: str = "user",
    reason: str = "",
    anchor_ref: str = "",
) -> ReviewGoalOut | None:
    """Update a goal with strict 2-level tree validation and optional audit trail."""
    row = await (await db.execute("SELECT * FROM review_goals WHERE id = ?", (goal_id,))).fetchone()
    if not row:
        return None
    existing = row_to_goal(row)
    updates = payload.model_dump(exclude_unset=True)
    log_reason = str(updates.pop("adjustment_reason", None) or reason or "").strip()
    if not updates and not log_reason:
        return existing

    if "parent_goal_id" in updates:
        await _validate_parent_assignment(
            db, parent_goal_id=updates["parent_goal_id"],
            target_year=existing.target_year, self_goal_id=goal_id,
        )
    if "life_domain" in updates and "category" not in updates and updates["life_domain"]:
        updates["category"] = LIFE_DOMAIN_TO_CATEGORY.get(str(updates["life_domain"]), existing.category)

    set_clauses: list[str] = []
    params: list[object] = []
    for key, val in updates.items():
        if isinstance(val, str):
            val = val.strip()
        set_clauses.append(f"{key} = ?")
        params.append(val)
    if log_reason:
        new_log = append_adjustment_log(
            str(row["adjustment_log_json"] or "[]"),
            actor=actor, action="update", reason=log_reason, anchor_ref=anchor_ref,
        )
        set_clauses.append("adjustment_log_json = ?")
        params.append(new_log)
    set_clauses.append("updated_at = datetime('now')")
    params.append(goal_id)

    await db.execute(f"UPDATE review_goals SET {', '.join(set_clauses)} WHERE id = ?", params)
    await db.commit()
    return await get_goal(db, goal_id)


async def create_goal_tree(
    db: aiosqlite.Connection,
    payload: GoalBatchTreeCreate,
    *,
    actor: str = "user",
    reason: str = "",
) -> ReviewGoalOut:
    """Atomically create 1 North Star parent goal and its child actions in a single transaction."""
    category = (payload.category or "").strip() or LIFE_DOMAIN_TO_CATEGORY.get(payload.life_domain, "life")
    adj_json = (
        append_adjustment_log("[]", actor=actor, action="create_tree", reason=reason)
        if reason.strip()
        else "[]"
    )
    cur = await db.execute(
        """
        INSERT INTO review_goals (
            target_year, parent_goal_id, title, category, life_domain, goal_type, goal_nature,
            why_note, check_in_date, status, progress_current, progress_target,
            adjustment_log_json, created_at, updated_at
        )
        VALUES (?, NULL, ?, ?, ?, ?, ?, ?, ?, 'active', 0, ?, ?, datetime('now'), datetime('now'))
        """,
        (
            payload.target_year, payload.title.strip(), category, payload.life_domain,
            payload.goal_type, payload.goal_nature, payload.why_note.strip(),
            payload.check_in_date, max(1, payload.progress_target), adj_json,
        ),
    )
    parent_id = int(cur.lastrowid or 1)
    for child in payload.children:
        await db.execute(
            """
            INSERT INTO review_goals (
                target_year, parent_goal_id, title, category, life_domain, goal_type, goal_nature,
                why_note, check_in_date, status, progress_current, progress_target,
                adjustment_log_json, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', 0, ?, '[]', datetime('now'), datetime('now'))
            """,
            (
                payload.target_year, parent_id, child.title.strip(), category, payload.life_domain,
                child.goal_type, child.goal_nature, child.why_note.strip(),
                child.check_in_date, max(1, child.progress_target),
            ),
        )
    await db.commit()
    rows = await (
        await db.execute(
            "SELECT * FROM review_goals WHERE id = ? OR parent_goal_id = ? ORDER BY id ASC",
            (parent_id, parent_id),
        )
    ).fetchall()
    return nest_goals_tree([row_to_goal(r) for r in rows])[0]


async def delete_goal(
    db: aiosqlite.Connection,
    goal_id: int,
    *,
    cascade_children: bool = False,
) -> bool:
    """Delete a goal safely; default unlinks children to top-level to prevent orphans."""
    exists = await (await db.execute("SELECT id FROM review_goals WHERE id = ?", (goal_id,))).fetchone()
    if not exists:
        return False
    if cascade_children:
        await db.execute("DELETE FROM review_goals WHERE parent_goal_id = ?", (goal_id,))
    else:
        await db.execute(
            "UPDATE review_goals SET parent_goal_id = NULL, updated_at = datetime('now') WHERE parent_goal_id = ?",
            (goal_id,),
        )
    cur = await db.execute("DELETE FROM review_goals WHERE id = ?", (goal_id,))
    await db.commit()
    return (cur.rowcount or 0) > 0
