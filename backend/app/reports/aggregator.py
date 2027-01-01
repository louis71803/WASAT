"""Read-only metrics aggregator across Firefly III, Scheduler, Pomodoro, Habits, and Diary."""

import calendar
from collections import Counter, defaultdict
from datetime import date
from typing import Any

import aiosqlite
from app.agent.attachments import get_monthly_attachments_summary
from app.diary.service import get_monthly_diary_summary
from app.finance.firefly_reports import build_monthly_financial_bundle
from app.reports.monthly_review_aggregator import aggregate_monthly_system_audit
from app.reports.schemas import (
    MonthlyReportMetrics,
    ReportCurrencyStat,
    ReportFocusStat,
    ReportHabitStat,
)
from app.settings.service import get_runtime_settings


def _get_month_date_range(month_str: str) -> tuple[date, date, int]:
    """Parse 'YYYY-MM' and return (first_day, last_day, total_days)."""
    parts = month_str.split("-")
    year = int(parts[0])
    month = int(parts[1])
    num_days = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, num_days), num_days


async def aggregate_financial_metrics(
    db: aiosqlite.Connection,
    month_str: str,
    *,
    bypass_cache: bool = False,
) -> tuple[bool, list[ReportCurrencyStat], dict[str, Any] | None]:
    """Query Firefly III native summary/insight endpoints with FX consolidation and zero-activity filter."""
    bundle = await build_monthly_financial_bundle(
        db, month_str, history_months=6, bypass_cache=bypass_cache
    )
    ff_ok = bool(bundle.get("firefly_available", False))
    stats = [ReportCurrencyStat(**item) for item in bundle.get("currency_stats", [])]
    return ff_ok, stats, bundle.get("consolidated")


async def aggregate_focus_metrics(
    db: aiosqlite.Connection,
    month_str: str,
) -> ReportFocusStat:
    """Aggregate Pomodoro focus sessions and completed schedules/todos."""
    first_d, last_d, _ = _get_month_date_range(month_str)
    start_str = first_d.strftime("%Y-%m-%d 00:00:00")
    end_str = last_d.strftime("%Y-%m-%d 23:59:59")
    start_iso = first_d.strftime("%Y-%m-%dT00:00:00")
    end_iso = last_d.strftime("%Y-%m-%dT23:59:59")

    pomo_cur = await db.execute(
        """
        SELECT task_title, elapsed_sec FROM pomodoro_sessions
        WHERE (started_at BETWEEN ? AND ? OR started_at BETWEEN ? AND ?)
          AND status IN ('completed', 'done', 'running', 'stopped')
        """,
        (start_str, end_str, start_iso, end_iso),
    )
    pomo_rows = await pomo_cur.fetchall()
    total_sessions = len(pomo_rows)
    total_sec = sum(int(r["elapsed_sec"]) for r in pomo_rows)
    total_min = total_sec // 60

    task_min: Counter[str] = Counter()
    for r in pomo_rows:
        t_name = str(r["task_title"]) or "專注任務"
        task_min[t_name] += int(r["elapsed_sec"]) // 60

    top_tasks = [{"title": title, "minutes": m} for title, m in task_min.most_common(5)]

    sched_cur = await db.execute(
        """
        SELECT kind, count(*) as cnt FROM schedule_items
        WHERE status = 'done'
          AND (start_at LIKE ? OR remind_at LIKE ? OR created_at LIKE ?)
        GROUP BY kind
        """,
        (f"{month_str}%", f"{month_str}%", f"{month_str}%"),
    )
    counts = {str(r["kind"]): int(r["cnt"]) for r in await sched_cur.fetchall()}

    return ReportFocusStat(
        total_sessions=total_sessions,
        total_minutes=total_min,
        completed_schedules_count=counts.get("schedule", 0),
        completed_todos_count=counts.get("todo", 0) + counts.get("reminder", 0),
        top_focus_tasks=top_tasks,
    )


async def aggregate_habits_metrics(
    db: aiosqlite.Connection,
    month_str: str,
) -> tuple[list[ReportHabitStat], float]:
    """Calculate habit target completion percentages for the month (daily & weekly)."""
    _, _, total_days = _get_month_date_range(month_str)
    weeks_in_month = max(1, round(total_days / 7))

    habits = await (await db.execute("SELECT * FROM habits WHERE archived = 0 ORDER BY id ASC")).fetchall()
    if not habits:
        return [], 0.0

    stats: list[ReportHabitStat] = []
    pct_sum = 0.0
    for h in habits:
        h_id = int(h["id"])
        freq = str(h["frequency_type"] or "daily")
        logs = await (
            await db.execute(
                "SELECT log_date, count FROM habit_logs WHERE habit_id = ? AND log_date LIKE ?",
                (h_id, f"{month_str}%"),
            )
        ).fetchall()

        daily_totals: dict[str, int] = defaultdict(int)
        for lr in logs:
            daily_totals[str(lr["log_date"])] += int(lr["count"])
        active_dates = {date.fromisoformat(d) for d, cnt in daily_totals.items() if cnt > 0}

        if freq == "weekly":
            target_per_wk = int(h["target_per_week"] or 1)
            week_days: Counter[tuple[int, int]] = Counter()
            for d in active_dates:
                iso = d.isocalendar()
                week_days[(iso.year, iso.week)] += 1
            successful_wks = sum(1 for cnt in week_days.values() if cnt >= target_per_wk)
            pct = min(100.0, round((successful_wks / weeks_in_month) * 100, 1))
            stats.append(
                ReportHabitStat(
                    habit_id=h_id,
                    name=str(h["name"]),
                    icon=str(h["icon"]),
                    frequency_type="weekly",
                    target_description=f"每週 {target_per_wk} 天 (當月共 {weeks_in_month} 週)",
                    actual_count=successful_wks,
                    target_count=weeks_in_month,
                    completion_pct=pct,
                )
            )
            pct_sum += pct
        else:
            actual_days = len(active_dates)
            pct = min(100.0, round((actual_days / total_days) * 100, 1))
            stats.append(
                ReportHabitStat(
                    habit_id=h_id,
                    name=str(h["name"]),
                    icon=str(h["icon"]),
                    frequency_type="daily",
                    target_description=f"每天 (當月共 {total_days} 天)",
                    actual_count=actual_days,
                    target_count=total_days,
                    completion_pct=pct,
                )
            )
            pct_sum += pct

    overall_pct = round(pct_sum / len(habits), 1) if habits else 0.0
    return stats, overall_pct


async def aggregate_monthly_metrics(
    db: aiosqlite.Connection,
    month_str: str,
    *,
    bypass_cache: bool = False,
) -> MonthlyReportMetrics:
    """Aggregate all domain metrics into MonthlyReportMetrics."""
    ff_ok, fin_stats, consolidated_fin = await aggregate_financial_metrics(
        db, month_str, bypass_cache=bypass_cache
    )
    focus_stats = await aggregate_focus_metrics(db, month_str)
    habit_stats, overall_pct = await aggregate_habits_metrics(db, month_str)

    settings = await get_runtime_settings(db)
    diary_summary = None
    if settings.feature_diary_enabled:
        d_summary = await get_monthly_diary_summary(db, month_str)
        if d_summary.total_entries > 0:
            diary_summary = d_summary.model_dump()

    attachments_summary = await get_monthly_attachments_summary(db, month_str)
    system_audit = await aggregate_monthly_system_audit(db, month_str, habit_stats)

    return MonthlyReportMetrics(
        month=month_str,
        firefly_available=ff_ok,
        financial_stats=fin_stats,
        focus_stats=focus_stats,
        habits_stats=habit_stats,
        overall_habit_pct=overall_pct,
        diary_summary=diary_summary,
        attachments=attachments_summary,
        consolidated_finance=consolidated_fin,
        system_audit=system_audit,
    )
