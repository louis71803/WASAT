"""Read-only metrics aggregator across Firefly III, Scheduler, Pomodoro, Habits, and Diary."""

import calendar
from collections import Counter, defaultdict
from datetime import date
from typing import Any

import aiosqlite
from app.diary.service import get_monthly_diary_summary
from app.finance.client import FireflyUnavailableError
from app.finance.service import _build_firefly_client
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


def _get_previous_month(month_str: str) -> str:
    """Return previous month 'YYYY-MM'."""
    first_d, _, _ = _get_month_date_range(month_str)
    if first_d.month == 1:
        return f"{first_d.year - 1}-12"
    return f"{first_d.year}-{first_d.month - 1:02d}"


async def aggregate_financial_metrics(
    db: aiosqlite.Connection,
    month_str: str,
) -> tuple[bool, list[ReportCurrencyStat]]:
    """Query Firefly III read-only and group by currency. Zero cross-currency mixing."""
    first_d, last_d, _ = _get_month_date_range(month_str)
    prev_month_str = _get_previous_month(month_str)
    prev_first_d, prev_last_d, _ = _get_month_date_range(prev_month_str)

    try:
        client, default_curr = await _build_firefly_client(db)
        currencies_data = await client.list_currencies()
        curr_codes = [
            str(c.get("attributes", {}).get("code", "")).upper()
            for c in currencies_data
            if c.get("attributes", {}).get("enabled", True)
        ]
        if not curr_codes:
            curr_codes = [default_curr]

        stats: list[ReportCurrencyStat] = []
        for code in curr_codes:
            tx_data_list = await client.list_transactions(
                start_date=first_d.isoformat(),
                end_date=last_d.isoformat(),
                tx_type=None,
                limit=500,
            )
            if not tx_data_list:
                continue

            spent = 0.0
            income = 0.0
            cat_spent: Counter[str] = Counter()

            for item in tx_data_list:
                for sub_tx in item.get("attributes", {}).get("transactions", []):
                    tx_curr = str(sub_tx.get("currency_code", "")).upper()
                    if tx_curr != code:
                        continue
                    try:
                        amt = float(sub_tx.get("amount", 0.0))
                    except (TypeError, ValueError):
                        amt = 0.0
                    ttype = str(sub_tx.get("type", "withdrawal"))
                    if ttype == "withdrawal":
                        spent += amt
                        cat_spent[str(sub_tx.get("category_name") or "其他")] += amt
                    elif ttype == "deposit":
                        income += amt

            top_cats: list[dict[str, Any]] = []
            for cat_name, cat_amt in cat_spent.most_common(4):
                pct = round((cat_amt / spent) * 100) if spent > 0 else 0
                top_cats.append({"name": cat_name, "amount": round(cat_amt, 2), "pct": pct})

            # Compare to prev month
            prev_tx_data = await client.list_transactions(
                start_date=prev_first_d.isoformat(),
                end_date=prev_last_d.isoformat(),
                tx_type="withdrawal",
                limit=500,
            )
            prev_spent = 0.0
            for item in prev_tx_data:
                for sub_tx in item.get("attributes", {}).get("transactions", []):
                    if str(sub_tx.get("currency_code", "")).upper() == code:
                        try:
                            prev_spent += float(sub_tx.get("amount", 0.0))
                        except (TypeError, ValueError):
                            pass
            change_pct: float | None = None
            if prev_spent > 0:
                change_pct = round(((spent - prev_spent) / prev_spent) * 100, 1)

            stats.append(
                ReportCurrencyStat(
                    currency=code,
                    total_spent=round(spent, 2),
                    total_income=round(income, 2),
                    net_savings=round(income - spent, 2),
                    top_categories=top_cats,
                    change_vs_last_month_pct=change_pct,
                )
            )

        return True, stats
    except (FireflyUnavailableError, OSError, ValueError):
        return False, []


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

    top_tasks = [
        {"title": title, "minutes": m}
        for title, m in task_min.most_common(5)
    ]

    sched_cur = await db.execute(
        """
        SELECT kind, count(*) as cnt FROM schedule_items
        WHERE status = 'done'
          AND (start_at LIKE ? OR remind_at LIKE ? OR created_at LIKE ?)
        GROUP BY kind
        """,
        (f"{month_str}%", f"{month_str}%", f"{month_str}%"),
    )
    sched_rows = await sched_cur.fetchall()
    counts = {str(r["kind"]): int(r["cnt"]) for r in sched_rows}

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

    # Number of weeks in this month (approx total_days / 7)
    weeks_in_month = max(1, round(total_days / 7))

    h_cur = await db.execute("SELECT * FROM habits WHERE archived = 0 ORDER BY id ASC")
    habits = await h_cur.fetchall()
    if not habits:
        return [], 0.0

    stats: list[ReportHabitStat] = []
    pct_sum = 0.0

    for h in habits:
        h_id = int(h["id"])
        freq = str(h["frequency_type"] or "daily")
        logs_cur = await db.execute(
            """
            SELECT log_date, count FROM habit_logs
            WHERE habit_id = ? AND log_date LIKE ?
            """,
            (h_id, f"{month_str}%"),
        )
        logs = await logs_cur.fetchall()

        daily_totals: dict[str, int] = defaultdict(int)
        for lr in logs:
            daily_totals[str(lr["log_date"])] += int(lr["count"])

        active_dates = {date.fromisoformat(d) for d, cnt in daily_totals.items() if cnt > 0}

        if freq == "weekly":
            target_per_wk = int(h["target_per_week"] or 1)
            # Group by ISO week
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
) -> MonthlyReportMetrics:
    """Aggregate all domain metrics into MonthlyReportMetrics."""
    ff_ok, fin_stats = await aggregate_financial_metrics(db, month_str)
    focus_stats = await aggregate_focus_metrics(db, month_str)
    habit_stats, overall_pct = await aggregate_habits_metrics(db, month_str)

    settings = await get_runtime_settings(db)
    diary_summary = None
    if settings.feature_diary_enabled:
        d_summary = await get_monthly_diary_summary(db, month_str)
        if d_summary.total_entries > 0:
            diary_summary = d_summary.model_dump()

    return MonthlyReportMetrics(
        month=month_str,
        firefly_available=ff_ok,
        financial_stats=fin_stats,
        focus_stats=focus_stats,
        habits_stats=habit_stats,
        overall_habit_pct=overall_pct,
        diary_summary=diary_summary,
    )
