"""Deterministic Python aggregator for M15L Weekly Reviews (zero LLM arithmetic)."""

from __future__ import annotations

import json
import re
from datetime import UTC, date, datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import aiosqlite
from app.core.config import get_settings
from app.habits.service import list_habits
from app.reports.goals_service import list_review_goals

_WEEK_ID_RE = re.compile(r"^(\d{4})-W(\d{2})$")
_FALLBACK_OFFSETS = {"Asia/Taipei": 8, "Asia/Tokyo": 9, "UTC": 0, "Europe/London": 0}


def _resolve_tz(tz_name: str) -> ZoneInfo | timezone:
    clean = (tz_name or "Asia/Taipei").strip() or "Asia/Taipei"
    try:
        return ZoneInfo(clean)
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        return timezone(timedelta(hours=_FALLBACK_OFFSETS.get(clean, 8)))


async def get_user_timezone_name(db: aiosqlite.Connection) -> str:
    row = await (await db.execute("SELECT value FROM app_settings WHERE key = 'timezone'")).fetchone()
    return str(row["value"]).strip() if (row and row["value"]) else get_settings().wasat_timezone


def resolve_week_bounds(
    week_id: str | None,
    tz_name: str,
    now_utc: datetime | None = None,
) -> tuple[str, str, str, date]:
    """Resolve canonical ISO week_id (YYYY-Www), Monday start_date, Sunday end_date, and local today."""
    cur_utc = now_utc or datetime.now(UTC)
    if cur_utc.tzinfo is None:
        cur_utc = cur_utc.replace(tzinfo=UTC)
    today_local = cur_utc.astimezone(_resolve_tz(tz_name)).date()

    if week_id and week_id.strip():
        m = _WEEK_ID_RE.match(week_id.strip().upper())
        if not m:
            raise ValueError(f"無效的週次格式：{week_id}（預期如 2027-W01）")
        iso_year, iso_week = int(m.group(1)), int(m.group(2))
        try:
            monday = date.fromisocalendar(iso_year, iso_week, 1)
        except ValueError as exc:
            raise ValueError(f"無效的 ISO 週次：{week_id}") from exc
    else:
        iso_year, iso_week, _ = today_local.isocalendar()
        monday = date.fromisocalendar(iso_year, iso_week, 1)

    sunday = monday + timedelta(days=6)
    canonical_id = f"{monday.isocalendar().year}-W{monday.isocalendar().week:02d}"
    return canonical_id, monday.isoformat(), sunday.isoformat(), today_local


def _parse_local_date(raw: str | None) -> date | None:
    if not raw or len(raw.strip()) < 10:
        return None
    try:
        return date.fromisoformat(raw.strip()[:10])
    except ValueError:
        return None


async def _collect_overdue_pending_todos(
    db: aiosqlite.Connection,
    today_local: date,
) -> list[dict[str, Any]]:
    """Collect up to 15 overdue or stale (>=5 days old) pending todos/reminders."""
    stale_cutoff = today_local - timedelta(days=5)
    rows = await (
        await db.execute(
            """
            SELECT id, kind, title, description, start_at, remind_at, created_at
            FROM schedule_items
            WHERE status = 'pending' AND kind IN ('todo', 'reminder')
            ORDER BY COALESCE(remind_at, start_at, created_at) ASC
            LIMIT 60
            """
        )
    ).fetchall()
    items: list[dict[str, Any]] = []
    for r in rows:
        due_raw = str(r["remind_at"] or r["start_at"] or "").strip()
        created_raw = str(r["created_at"] or "").strip()
        due_dt = _parse_local_date(due_raw)
        created_dt = _parse_local_date(created_raw)

        overdue_days = 0
        if due_dt is not None and due_dt < today_local:
            overdue_days = (today_local - due_dt).days
        elif due_dt is None and created_dt is not None and created_dt <= stale_cutoff:
            overdue_days = (today_local - created_dt).days
        else:
            continue

        items.append(
            {
                "schedule_id": int(r["id"]),
                "kind": str(r["kind"]),
                "title": str(r["title"]),
                "description": str(r["description"] or ""),
                "due_or_created": (due_raw or created_raw)[:16].replace("T", " "),
                "overdue_days": overdue_days,
            }
        )
        if len(items) >= 15:
            break
    return items


async def _collect_habits_and_entries(
    db: aiosqlite.Connection,
    start_date: str,
    end_date: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    habits = await list_habits(db, include_archived=False)
    by_id = {h.id: h for h in habits}

    log_rows = await (
        await db.execute(
            """
            SELECT habit_id, COUNT(DISTINCT log_date) AS active_days, SUM(count) AS total_cnt
            FROM habit_logs
            WHERE log_date >= ? AND log_date <= ?
            GROUP BY habit_id
            """,
            (start_date, end_date),
        )
    ).fetchall()
    logs_map = {int(r["habit_id"]): (int(r["active_days"] or 0), float(r["total_cnt"] or 0)) for r in log_rows}

    entry_rows = await (
        await db.execute(
            """
            SELECT e.id, e.habit_id, e.log_date, e.amount, e.summary, e.content_md, e.metrics_json,
                   h.name AS habit_name, h.icon AS habit_icon, h.unit AS habit_unit
            FROM habit_entries e
            JOIN habits h ON h.id = e.habit_id
            WHERE e.log_date >= ? AND e.log_date <= ?
            ORDER BY e.log_date DESC, e.id DESC
            LIMIT 25
            """,
            (start_date, end_date),
        )
    ).fetchall()

    entry_amount_by_habit: dict[int, float] = {}
    highlights: list[dict[str, Any]] = []
    for er in entry_rows:
        hid = int(er["habit_id"])
        amt = float(er["amount"] or 0)
        entry_amount_by_habit[hid] = round(entry_amount_by_habit.get(hid, 0.0) + amt, 2)
        try:
            metrics = json.loads(str(er["metrics_json"] or "{}"))
            if not isinstance(metrics, dict):
                metrics = {}
        except json.JSONDecodeError:
            metrics = {}
        h_obj = by_id.get(hid)
        highlights.append(
            {
                "entry_id": int(er["id"]),
                "habit_id": hid,
                "habit_name": str(er["habit_name"]),
                "habit_icon": str(er["habit_icon"] or "✨"),
                "unit": str(er["habit_unit"] or "次"),
                "log_date": str(er["log_date"]),
                "amount": amt,
                "summary": str(er["summary"] or ""),
                "content_md": str(er["content_md"] or "")[:240],
                "metrics": metrics,
                "total_progress": h_obj.total_progress if h_obj else None,
                "total_target": h_obj.total_target if h_obj else None,
                "progress_pct": h_obj.progress_pct if h_obj else None,
            }
        )

    habit_stats: list[dict[str, Any]] = []
    for h in habits:
        active_days, log_sum = logs_map.get(h.id, (0, 0.0))
        wk_target = (h.target_per_week or 1) if h.frequency_type == "weekly" else 7
        pct = min(100, round((active_days / max(1, wk_target)) * 100))
        habit_stats.append(
            {
                "habit_id": h.id,
                "name": h.name,
                "icon": h.icon,
                "unit": h.unit,
                "frequency_type": h.frequency_type,
                "week_checkins": active_days,
                "week_amount": entry_amount_by_habit.get(h.id, log_sum),
                "week_target": wk_target,
                "completion_pct": pct,
                "current_streak": h.current_streak,
                "total_progress": h.total_progress,
                "total_target": h.total_target,
                "progress_pct": h.progress_pct,
            }
        )
    return habit_stats, highlights


async def aggregate_weekly_snapshot(
    db: aiosqlite.Connection,
    *,
    start_date: str,
    end_date: str,
    today_local: date,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Aggregate deterministic weekly metrics, overdue pending todos, next 7d preview, and clues."""
    done_rows = await (
        await db.execute(
            """
            SELECT kind, title FROM schedule_items
            WHERE status = 'done'
              AND substr(COALESCE(start_at, remind_at, created_at), 1, 10) >= ?
              AND substr(COALESCE(start_at, remind_at, created_at), 1, 10) <= ?
            """,
            (start_date, end_date),
        )
    ).fetchall()
    completed_schedules = sum(1 for r in done_rows if str(r["kind"]) == "schedule")
    completed_todos = sum(1 for r in done_rows if str(r["kind"]) != "schedule")

    pomo_row = await (
        await db.execute(
            """
            SELECT COUNT(*) AS cnt, COALESCE(SUM(duration_sec), 0) AS sec
            FROM pomodoro_sessions
            WHERE status = 'completed'
              AND substr(COALESCE(ended_at, started_at), 1, 10) >= ?
              AND substr(COALESCE(ended_at, started_at), 1, 10) <= ?
            """,
            (start_date, end_date),
        )
    ).fetchone()
    pomo_sessions = int(pomo_row["cnt"]) if pomo_row else 0
    pomo_minutes = round(int(pomo_row["sec"] or 0) / 60) if pomo_row else 0

    habit_stats, highlights = await _collect_habits_and_entries(db, start_date, end_date)
    end_dt = date.fromisoformat(end_date)
    active_goals = await list_review_goals(
        db, target_year=end_dt.year, as_tree=True, include_habit_progress=True
    )
    overdue_items = await _collect_overdue_pending_todos(db, today_local)

    next_start = (end_dt + timedelta(days=1)).isoformat()
    next_end = (end_dt + timedelta(days=7)).isoformat()
    next_rows = await (
        await db.execute(
            """
            SELECT id, kind, title, category, start_at, remind_at, status
            FROM schedule_items
            WHERE status = 'pending'
              AND substr(COALESCE(start_at, remind_at), 1, 10) >= ?
              AND substr(COALESCE(start_at, remind_at), 1, 10) <= ?
            ORDER BY COALESCE(start_at, remind_at) ASC
            LIMIT 25
            """,
            (next_start, next_end),
        )
    ).fetchall()
    next_preview = [dict(r) for r in next_rows]

    diary_rows = await (
        await db.execute(
            "SELECT entry_date, title FROM diary_entries WHERE entry_date >= ? AND entry_date <= ? ORDER BY entry_date DESC LIMIT 5",
            (start_date, end_date),
        )
    ).fetchall()
    msg_rows = await (
        await db.execute(
            "SELECT content FROM messages WHERE role = 'user' AND substr(created_at, 1, 10) >= ? ORDER BY id DESC LIMIT 12",
            (start_date,),
        )
    ).fetchall()

    stats = {
        "completed_schedules": completed_schedules,
        "completed_todos": completed_todos,
        "pomodoro_sessions": pomo_sessions,
        "pomodoro_minutes": pomo_minutes,
        "habit_stats": habit_stats,
        "habit_entry_highlights": highlights,
        "active_goals_tree": [g.model_dump() for g in active_goals],
    }
    clues = {
        "completed_titles": [str(r["title"]) for r in done_rows[:12]],
        "diary_titles": [f"{r['entry_date']} {r['title']}" for r in diary_rows if r["title"]],
        "recent_user_snippets": [str(r["content"])[:90] for r in msg_rows if str(r["content"]).strip()],
    }
    return stats, overdue_items, next_preview, clues
