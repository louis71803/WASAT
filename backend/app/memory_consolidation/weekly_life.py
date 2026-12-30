"""Weekly (ISO-week paced) read-only 7-day cross-module life rhythm summary for L4 Dreamer."""

from __future__ import annotations

import asyncio
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta

import aiosqlite

from app.agent.persona import get_local_now
from app.core.config import get_settings
from app.finance.client import FireflyUnavailableError
from app.finance.service import _build_firefly_client
from app.habits.streaks import compute_streaks, compute_weekly_streaks

WEEKLY_LIFE_SETTING_KEY = "consolidation_last_weekly_life_week"
LOGICAL_DAY_CUTOFF_HOURS = 4
FIREFLY_WEEKLY_TIMEOUT_SEC = 3.0
MAX_WEEKLY_SUMMARY_CHARS = 450


def _logical_local_date(tz_name: str, now_utc: datetime | None = None) -> date:
    """Compute local logical day using 04:00 AM cutoff to avoid late-night Sunday mis-rollover."""
    base = now_utc or datetime.now(UTC)
    ref = base.replace(tzinfo=UTC) if base.tzinfo is None else base.astimezone(UTC)
    local_dt, _ = get_local_now(tz_name, now_utc=ref)
    return (local_dt - timedelta(hours=LOGICAL_DAY_CUTOFF_HOURS)).date()


def get_current_iso_week_key(tz_name: str, now_utc: datetime | None = None) -> str:
    """Return local logical-day ISO week key formatted as 'YYYY-Www' (e.g. '2026-W53')."""
    iso = _logical_local_date(tz_name, now_utc=now_utc).isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


async def should_collect_weekly_life_summary(
    db: aiosqlite.Connection, now_utc: datetime | None = None
) -> tuple[bool, str]:
    """Return (should_collect, current_iso_week) comparing app_settings cursor to current ISO week."""
    rows = await (
        await db.execute(
            "SELECT key, value FROM app_settings WHERE key IN ('timezone', ?)",
            (WEEKLY_LIFE_SETTING_KEY,),
        )
    ).fetchall()
    mapping = {str(r["key"]): str(r["value"] or "").strip() for r in rows}
    tz_name = mapping.get("timezone") or get_settings().wasat_timezone
    current_week = get_current_iso_week_key(tz_name, now_utc=now_utc)
    return (mapping.get(WEEKLY_LIFE_SETTING_KEY, "") != current_week), current_week


async def save_weekly_life_week(db: aiosqlite.Connection, iso_week: str) -> None:
    """Persist completed ISO week key in app_settings after Layer-A brief succeeds."""
    await db.execute(
        "INSERT INTO app_settings (key, value, is_secret, updated_at) VALUES (?, ?, 0, datetime('now')) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')",
        (WEEKLY_LIFE_SETTING_KEY, iso_week),
    )
    await db.commit()


async def _collect_pomodoro_line(db: aiosqlite.Connection, start_iso: str, end_iso: str) -> str:
    row = await (
        await db.execute(
            "SELECT COUNT(*) AS cnt, COALESCE(SUM(elapsed_sec), 0) AS total_sec FROM pomodoro_sessions "
            "WHERE substr(started_at, 1, 10) BETWEEN ? AND ? "
            "AND status IN ('completed', 'done', 'stopped') AND elapsed_sec > 0",
            (start_iso, end_iso),
        )
    ).fetchone()
    cnt = int(row["cnt"]) if row else 0
    if cnt <= 0:
        return ""
    return f"- 專注番茄鐘：共完成 {cnt} 顆番茄鐘，累計專注 {int(row['total_sec']) // 60} 分鐘"


async def _collect_schedule_line(db: aiosqlite.Connection, start_iso: str, end_iso: str) -> str:
    rows = await (
        await db.execute(
            "SELECT status, COUNT(*) AS cnt FROM schedule_items "
            "WHERE substr(COALESCE(start_at, remind_at, created_at), 1, 10) BETWEEN ? AND ? GROUP BY status",
            (start_iso, end_iso),
        )
    ).fetchall()
    counts = {str(r["status"]): int(r["cnt"]) for r in rows}
    done_cnt, pending_cnt = counts.get("done", 0), counts.get("pending", 0)
    if done_cnt <= 0 and pending_cnt <= 0:
        return ""
    return f"- 排程與待辦：近 7 天完成 {done_cnt} 項，待處理 {pending_cnt} 項"


async def _collect_habits_line(db: aiosqlite.Connection, start_date: date, end_date: date) -> str:
    feat = await (await db.execute("SELECT value FROM app_settings WHERE key = 'feature_habits_enabled'")).fetchone()
    if feat and str(feat["value"]).strip().lower() in ("0", "false", "no", "off"):
        return ""
    habits = await (
        await db.execute("SELECT id, name, frequency_type, target_per_week FROM habits WHERE archived = 0 ORDER BY id ASC")
    ).fetchall()
    summaries: list[tuple[int, str]] = []
    for h in habits:
        logs = await (
            await db.execute(
                "SELECT log_date, SUM(count) AS total_cnt FROM habit_logs WHERE habit_id = ? GROUP BY log_date",
                (int(h["id"]),),
            )
        ).fetchall()
        active_dates: set[date] = set()
        for lr in logs:
            if int(lr["total_cnt"] or 0) > 0:
                try:
                    active_dates.add(date.fromisoformat(str(lr["log_date"])))
                except ValueError:
                    pass
        week_days = sum(1 for d in active_dates if start_date <= d <= end_date)
        if week_days <= 0:
            continue
        if str(h["frequency_type"] or "daily") == "weekly":
            streak, _, _ = compute_weekly_streaks(active_dates, end_date, int(h["target_per_week"] or 1))
            streak_txt = f"（連勝 {streak} 週）" if streak > 0 else ""
        else:
            streak, _ = compute_streaks(active_dates, end_date)
            streak_txt = f"（連勝 {streak} 天）" if streak > 0 else ""
        summaries.append((week_days, f"{str(h['name']).strip()} {week_days} 天{streak_txt}"))
    if not summaries:
        return ""
    summaries.sort(key=lambda item: item[0], reverse=True)
    return "- 習慣打卡：" + "、".join(text for _, text in summaries[:5])


async def _collect_firefly_line(db: aiosqlite.Connection, start_iso: str, end_iso: str) -> str:
    try:
        client, _ = await _build_firefly_client(db)
        if not client.base_url or not client.api_token:
            return ""
        client.timeout = FIREFLY_WEEKLY_TIMEOUT_SEC
        tx_items = await asyncio.wait_for(
            client.list_transactions(start_date=start_iso, end_date=end_iso, tx_type="withdrawal", limit=500),
            timeout=FIREFLY_WEEKLY_TIMEOUT_SEC,
        )
    except (FireflyUnavailableError, TimeoutError, OSError, ValueError, RuntimeError):
        return ""

    totals: dict[str, float] = defaultdict(float)
    cat_by_curr: dict[str, Counter[str]] = defaultdict(Counter)
    for item in tx_items:
        for sub_tx in item.get("attributes", {}).get("transactions", []):
            if str(sub_tx.get("type", "withdrawal")) != "withdrawal":
                continue
            code = str(sub_tx.get("currency_code") or "").strip().upper()
            try:
                amt = float(sub_tx.get("amount", 0.0))
            except (TypeError, ValueError):
                continue
            if code and amt > 0:
                totals[code] += amt
                cat_by_curr[code][str(sub_tx.get("category_name") or "").strip() or "其他"] += amt
    if not totals:
        return ""
    parts = [
        f"{code} 支出約 {amt:,.0f}"
        + (f"（主要為 {'、'.join(n for n, _ in cat_by_curr[code].most_common(2))}）" if cat_by_curr[code] else "")
        for code, amt in totals.items()
    ]
    return "- 消費趨勢：" + "；".join(parts)


async def collect_weekly_life_summary(
    db: aiosqlite.Connection, tz_name: str, now_utc: datetime | None = None
) -> str:
    """Collect a compact read-only 7-day life rhythm summary (<= 450 chars) for Layer-A L3 brief."""
    logical_today = _logical_local_date(tz_name, now_utc=now_utc)
    end_date, start_date = logical_today - timedelta(days=1), logical_today - timedelta(days=7)
    start_iso, end_iso = start_date.isoformat(), end_date.isoformat()
    lines = [
        await _collect_pomodoro_line(db, start_iso, end_iso),
        await _collect_schedule_line(db, start_iso, end_iso),
        await _collect_habits_line(db, start_date, end_date),
        await _collect_firefly_line(db, start_iso, end_iso),
    ]
    non_empty = [ln for ln in lines if ln]
    if not non_empty:
        return ""
    body = f"統計區間：{start_iso} ～ {end_iso}\n" + "\n".join(non_empty)
    return body if len(body) <= MAX_WEEKLY_SUMMARY_CHARS else body[: MAX_WEEKLY_SUMMARY_CHARS - 1].rstrip() + "…"
