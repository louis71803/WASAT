"""Cross-year Review Goals CRUD and one-click schedule/habit conversion service."""

from __future__ import annotations

import aiosqlite
from app.habits.schemas import HabitCreate
from app.habits.service import create_habit
from app.reports.annual_schemas import (
    GoalLinkHabitRequest,
    GoalLinkScheduleRequest,
    ReviewGoalCreate,
    ReviewGoalResponse,
    ReviewGoalUpdate,
)
from app.scheduler.schemas import ScheduleItemCreate
from app.scheduler.service import create_schedule_item


def _row_to_goal(row: aiosqlite.Row) -> ReviewGoalResponse:
    return ReviewGoalResponse(
        id=int(row["id"]),
        target_year=int(row["target_year"]),
        title=str(row["title"]),
        category=str(row["category"] or "life"),
        goal_type=str(row["goal_type"] or "annual_goal"),  # type: ignore[arg-type]
        why_note=str(row["why_note"] or ""),
        check_in_date=str(row["check_in_date"]) if row["check_in_date"] else None,
        status=str(row["status"] or "active"),  # type: ignore[arg-type]
        miss_reason=str(row["miss_reason"]) if row["miss_reason"] else None,  # type: ignore[arg-type]
        reflection_note=str(row["reflection_note"] or ""),
        linked_schedule_id=int(row["linked_schedule_id"]) if row["linked_schedule_id"] is not None else None,
        linked_habit_id=int(row["linked_habit_id"]) if row["linked_habit_id"] is not None else None,
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


async def list_review_goals(
    db: aiosqlite.Connection,
    *,
    target_year: int | None = None,
) -> list[ReviewGoalResponse]:
    if target_year is not None:
        rows = await (
            await db.execute(
                "SELECT * FROM review_goals WHERE target_year = ? ORDER BY id ASC",
                (target_year,),
            )
        ).fetchall()
    else:
        rows = await (
            await db.execute("SELECT * FROM review_goals ORDER BY target_year DESC, id ASC")
        ).fetchall()
    return [_row_to_goal(r) for r in rows]


async def get_review_goal(db: aiosqlite.Connection, goal_id: int) -> ReviewGoalResponse | None:
    row = await (await db.execute("SELECT * FROM review_goals WHERE id = ?", (goal_id,))).fetchone()
    return _row_to_goal(row) if row else None


async def create_review_goal(db: aiosqlite.Connection, payload: ReviewGoalCreate) -> ReviewGoalResponse:
    cur = await db.execute(
        """
        INSERT INTO review_goals (
            target_year, title, category, goal_type, why_note,
            check_in_date, status, miss_reason, reflection_note,
            created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'), datetime('now'))
        """,
        (
            payload.target_year,
            payload.title.strip(),
            payload.category.strip() or "life",
            payload.goal_type,
            payload.why_note.strip(),
            payload.check_in_date,
            payload.status,
            payload.miss_reason,
            payload.reflection_note.strip(),
        ),
    )
    await db.commit()
    goal = await get_review_goal(db, int(cur.lastrowid or 1))
    assert goal is not None
    return goal


async def update_review_goal(
    db: aiosqlite.Connection,
    goal_id: int,
    payload: ReviewGoalUpdate,
) -> ReviewGoalResponse | None:
    existing = await get_review_goal(db, goal_id)
    if not existing:
        return None
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        return existing

    set_clauses: list[str] = []
    params: list[object] = []
    for key, val in updates.items():
        if isinstance(val, str):
            val = val.strip()
        set_clauses.append(f"{key} = ?")
        params.append(val)
    set_clauses.append("updated_at = datetime('now')")
    params.append(goal_id)

    await db.execute(f"UPDATE review_goals SET {', '.join(set_clauses)} WHERE id = ?", params)
    await db.commit()
    return await get_review_goal(db, goal_id)


async def delete_review_goal(db: aiosqlite.Connection, goal_id: int) -> bool:
    cur = await db.execute("DELETE FROM review_goals WHERE id = ?", (goal_id,))
    await db.commit()
    return (cur.rowcount or 0) > 0


async def link_goal_to_schedule(
    db: aiosqlite.Connection,
    goal_id: int,
    payload: GoalLinkScheduleRequest,
) -> ReviewGoalResponse | None:
    """Create a reminder in scheduler (publishing ScheduleChangedEvent for Google sync) and link it."""
    goal = await get_review_goal(db, goal_id)
    if not goal:
        return None
    raw_remind = (payload.remind_at or "").strip()
    if not raw_remind:
        base_day = goal.check_in_date or f"{goal.target_year}-06-30"
        raw_remind = f"{base_day}T09:00:00"
    elif len(raw_remind) == 10:
        raw_remind = f"{raw_remind}T09:00:00"

    title = (payload.title or "").strip() or f"📌 回看目標：{goal.title}"
    created = await create_schedule_item(
        db,
        ScheduleItemCreate(
            kind="reminder",
            title=title[:120],
            description=goal.why_note or f"{goal.target_year} 年度回顧回看提醒",
            category=goal.category,
            start_at=raw_remind,
            remind_at=raw_remind,
        ),
        emit_event=True,
    )
    await db.execute(
        "UPDATE review_goals SET linked_schedule_id = ?, check_in_date = COALESCE(check_in_date, ?), updated_at = datetime('now') WHERE id = ?",
        (created.id, raw_remind[:10], goal_id),
    )
    await db.commit()
    return await get_review_goal(db, goal_id)


async def link_goal_to_habit(
    db: aiosqlite.Connection,
    goal_id: int,
    payload: GoalLinkHabitRequest,
) -> ReviewGoalResponse | None:
    """Create a tracked habit (publishing HabitChangedEvent) and link it to the goal."""
    goal = await get_review_goal(db, goal_id)
    if not goal:
        return None
    habit_name = (payload.name or "").strip() or goal.title[:60]
    created_habit = await create_habit(
        db,
        HabitCreate(
            name=habit_name,
            icon=payload.icon,
            unit=payload.unit,
            target_per_day=payload.target_per_day,
            frequency_type=payload.frequency_type,
            target_per_week=payload.target_per_week if payload.frequency_type == "weekly" else None,
        ),
    )
    await db.execute(
        "UPDATE review_goals SET linked_habit_id = ?, updated_at = datetime('now') WHERE id = ?",
        (created_habit.id, goal_id),
    )
    await db.commit()
    return await get_review_goal(db, goal_id)
