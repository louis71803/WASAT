"""Growth statistics aggregation (8-week trend and numeric metrics_json series) for habits."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any

import aiosqlite

from app.habits.enrichment import enrich_habit_row, get_user_local_today
from app.habits.entries_schemas import (
    HabitGrowthStatsResponse,
    MetricSeries,
    MetricSeriesPoint,
    WeeklyTrendPoint,
)


def _parse_json_dict(raw: Any) -> dict[str, Any]:
    try:
        parsed = json.loads(str(raw or "{}"))
        return parsed if isinstance(parsed, dict) else {}
    except (json.JSONDecodeError, TypeError):
        return {}


async def get_habit_growth_stats(
    db: aiosqlite.Connection,
    habit_id: int,
    *,
    weeks: int = 8,
    now_utc: datetime | None = None,
) -> HabitGrowthStatsResponse | None:
    """Aggregate 8-week trend bars and auto-discovered numeric metrics_json series for a habit."""
    habit_row = await (await db.execute("SELECT * FROM habits WHERE id = ?", (habit_id,))).fetchone()
    if not habit_row:
        return None

    today = await get_user_local_today(db, now_utc=now_utc)
    enriched = await enrich_habit_row(db, habit_row, today)
    week_count = max(2, min(26, int(weeks)))
    this_monday = today - timedelta(days=today.weekday())
    week_starts = [this_monday - timedelta(days=7 * i) for i in range(week_count - 1, -1, -1)]
    first_week_iso = week_starts[0].isoformat()

    entry_rows = await (
        await db.execute(
            "SELECT id, habit_log_id, log_date, amount, summary, metrics_json FROM habit_entries "
            "WHERE habit_id = ? ORDER BY log_date ASC, id ASC",
            (habit_id,),
        )
    ).fetchall()
    log_rows = await (
        await db.execute("SELECT id, log_date, count FROM habit_logs WHERE habit_id = ? ORDER BY log_date ASC", (habit_id,))
    ).fetchall()

    linked_log_ids = {int(r["habit_log_id"]) for r in entry_rows if r["habit_log_id"] is not None}
    wk_amount: dict[str, float] = defaultdict(float)
    wk_entries: dict[str, int] = defaultdict(int)
    wk_days: dict[str, set[str]] = defaultdict(set)
    all_active_days: set[str] = set()
    total_amount = 0.0
    metric_buckets: dict[str, list[MetricSeriesPoint]] = defaultdict(list)

    def _bucket_week(d_str: str) -> str | None:
        if d_str < first_week_iso:
            return None
        try:
            d = date.fromisoformat(d_str[:10])
        except ValueError:
            return None
        return (d - timedelta(days=d.weekday())).isoformat()

    for er in entry_rows:
        d_str = str(er["log_date"])[:10]
        amt = float(er["amount"] or 0.0)
        total_amount += amt
        if amt > 0:
            all_active_days.add(d_str)
        wk_key = _bucket_week(d_str)
        if wk_key:
            wk_amount[wk_key] += amt
            wk_entries[wk_key] += 1
            if amt > 0:
                wk_days[wk_key].add(d_str)
        for mk, mv in _parse_json_dict(er["metrics_json"]).items():
            if isinstance(mv, (int, float)) and not isinstance(mv, bool):
                metric_buckets[str(mk).strip()].append(
                    MetricSeriesPoint(date=d_str, value=round(float(mv), 2), summary=str(er["summary"] or "")[:60])
                )

    for lr in log_rows:
        if int(lr["id"]) in linked_log_ids:
            continue
        d_str = str(lr["log_date"])[:10]
        cnt = float(lr["count"] or 0)
        total_amount += cnt
        if cnt > 0:
            all_active_days.add(d_str)
        wk_key = _bucket_week(d_str)
        if wk_key:
            wk_amount[wk_key] += cnt
            wk_entries[wk_key] += 1
            if cnt > 0:
                wk_days[wk_key].add(d_str)

    weekly_trend = [
        WeeklyTrendPoint(
            week_label=ws.strftime("%m/%d"),
            week_start=ws.isoformat(),
            total_amount=round(wk_amount.get(ws.isoformat(), 0.0), 2),
            entry_count=wk_entries.get(ws.isoformat(), 0),
            active_days=len(wk_days.get(ws.isoformat(), set())),
        )
        for ws in week_starts
    ]

    ranked_keys = sorted(metric_buckets.keys(), key=lambda k: len(metric_buckets[k]), reverse=True)[:6]
    metric_series = [
        MetricSeries(
            key=k,
            latest_value=metric_buckets[k][-1].value,
            max_value=max(p.value for p in metric_buckets[k]),
            min_value=min(p.value for p in metric_buckets[k]),
            points=metric_buckets[k][-40:],
        )
        for k in ranked_keys
        if metric_buckets[k]
    ]

    return HabitGrowthStatsResponse(
        habit_id=habit_id,
        habit_name=enriched.name,
        unit=enriched.unit,
        total_amount=round(total_amount, 2),
        total_progress=enriched.total_progress,
        total_target=enriched.total_target,
        progress_pct=enriched.progress_pct,
        total_entries=len(entry_rows),
        active_days=len(all_active_days),
        current_streak=enriched.current_streak,
        longest_streak=enriched.longest_streak,
        weekly_trend=weekly_trend,
        metric_series=metric_series,
    )
