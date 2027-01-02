"""Reports-layer Review Goals facade with habit progress enrichment and idempotent links."""

from __future__ import annotations

import aiosqlite
from app.goals.schemas import (
    GoalBatchTreeCreate,
    LinkedHabitSummary,
    ReviewGoalCreate,
    ReviewGoalOut,
    ReviewGoalUpdate,
)
from app.goals.service import (
    create_goal,
    create_goal_tree,
    delete_goal,
    get_goal,
    list_goals,
    nest_goals_tree,
    update_goal,
)
from app.habits.schemas import HabitCreate, HabitResponse
from app.habits.service import create_habit, list_habits
from app.reports.annual_schemas import GoalLinkHabitRequest, GoalLinkScheduleRequest
from app.scheduler.schemas import ScheduleItemCreate
from app.scheduler.service import create_schedule_item


def _habit_to_summary(h: HabitResponse) -> LinkedHabitSummary:
    return LinkedHabitSummary(
        habit_id=h.id,
        name=h.name,
        icon=h.icon,
        unit=h.unit,
        current_streak=h.current_streak,
        streak_unit="week" if h.streak_unit == "week" else "day",
        today_checked_in=h.today_checked_in,
        today_amount=h.today_amount,
        target_per_day=h.target_per_day,
        total_progress=h.total_progress,
        total_target=h.total_target,
        progress_pct=h.progress_pct,
        is_total_completed=h.is_total_completed,
    )


async def enrich_goals_with_habit_progress(
    db: aiosqlite.Connection,
    goals: list[ReviewGoalOut],
) -> list[ReviewGoalOut]:
    """Attach live habit progress summaries for any goals referencing linked_habit_id."""
    needed_ids = {g.linked_habit_id for g in goals if g.linked_habit_id is not None}
    if not needed_ids:
        return goals
    all_habits = await list_habits(db, include_archived=True)
    by_id = {h.id: _habit_to_summary(h) for h in all_habits if h.id in needed_ids}
    return [
        g.model_copy(update={"linked_habit_summary": by_id.get(g.linked_habit_id)})
        if g.linked_habit_id in by_id
        else g
        for g in goals
    ]


async def list_review_goals(
    db: aiosqlite.Connection,
    *,
    target_year: int | None = None,
    as_tree: bool = False,
    include_habit_progress: bool = False,
    life_domain: str | None = None,
    goal_nature: str | None = None,
    status: str | None = None,
) -> list[ReviewGoalOut]:
    """List goals with optional live habit progress and 2-level parent-child tree nesting."""
    flat = await list_goals(
        db,
        target_year=target_year,
        life_domain=life_domain,
        goal_nature=goal_nature,
        status=status,
    )
    if include_habit_progress:
        flat = await enrich_goals_with_habit_progress(db, flat)
    return nest_goals_tree(flat) if as_tree else flat


async def get_review_goal(db: aiosqlite.Connection, goal_id: int) -> ReviewGoalOut | None:
    return await get_goal(db, goal_id)


async def create_review_goal(db: aiosqlite.Connection, payload: ReviewGoalCreate) -> ReviewGoalOut:
    return await create_goal(db, payload)


async def create_review_goal_tree(
    db: aiosqlite.Connection,
    payload: GoalBatchTreeCreate,
) -> ReviewGoalOut:
    return await create_goal_tree(db, payload)


async def update_review_goal(
    db: aiosqlite.Connection,
    goal_id: int,
    payload: ReviewGoalUpdate,
) -> ReviewGoalOut | None:
    return await update_goal(db, goal_id, payload)


async def delete_review_goal(
    db: aiosqlite.Connection,
    goal_id: int,
    *,
    cascade_children: bool = False,
) -> bool:
    return await delete_goal(db, goal_id, cascade_children=cascade_children)


async def link_goal_to_schedule(
    db: aiosqlite.Connection,
    goal_id: int,
    payload: GoalLinkScheduleRequest,
) -> ReviewGoalOut | None:
    """Idempotently schedule a check-in reminder (avoiding duplicate Google Tasks)."""
    goal = await get_review_goal(db, goal_id)
    if not goal:
        return None
    if goal.linked_schedule_id is not None:
        existing_sched = await (
            await db.execute("SELECT id FROM schedule_items WHERE id = ?", (goal.linked_schedule_id,))
        ).fetchone()
        if existing_sched is not None:
            return goal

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
) -> ReviewGoalOut | None:
    """Bind an existing habit (zero 409) or create a new tracked habit and link it."""
    goal = await get_review_goal(db, goal_id)
    if not goal:
        return None

    if payload.existing_habit_id is not None:
        if goal.linked_habit_id == payload.existing_habit_id:
            return goal
        h_row = await (
            await db.execute("SELECT id FROM habits WHERE id = ?", (payload.existing_habit_id,))
        ).fetchone()
        if not h_row:
            raise KeyError(f"Habit id={payload.existing_habit_id} not found")
        await db.execute(
            "UPDATE review_goals SET linked_habit_id = ?, goal_nature = 'habit', updated_at = datetime('now') WHERE id = ?",
            (payload.existing_habit_id, goal_id),
        )
        await db.commit()
        return await get_review_goal(db, goal_id)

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
        "UPDATE review_goals SET linked_habit_id = ?, goal_nature = 'habit', updated_at = datetime('now') WHERE id = ?",
        (created_habit.id, goal_id),
    )
    await db.commit()
    return await get_review_goal(db, goal_id)
