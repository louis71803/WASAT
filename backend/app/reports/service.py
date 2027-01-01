"""Business logic for generating monthly reports, preserving reflections, and publishing events."""

import json
from datetime import UTC, datetime
from typing import Any

import aiosqlite
from app.agent.daily_rotation import append_proactive_message_to_daily_conversation
from app.agent.persona import ensure_default_persona, resolve_active_persona_id
from app.core.events import ProactiveMessageEvent, event_bus
from app.core.persona_vars import load_persona_var_values, render_persona_placeholders
from app.notifications.service import create_notification
from app.reports.aggregator import aggregate_monthly_metrics
from app.reports.monthly_writer import generate_llm_summary_md
from app.reports.schemas import (
    MonthlyReflectionPayload,
    MonthlyReportListItem,
    MonthlyReportMetrics,
    MonthlyReportResponse,
)


def _parse_reflection(raw: Any) -> MonthlyReflectionPayload | None:
    if not raw:
        return None
    try:
        parsed = json.loads(str(raw)) if isinstance(raw, str) else raw
        if isinstance(parsed, dict):
            return MonthlyReflectionPayload(**parsed)
    except (json.JSONDecodeError, ValueError, TypeError):
        return None
    return None


async def _resolve_persona_meta(
    db: aiosqlite.Connection,
    persona_id: int | None,
) -> tuple[int, str, str]:
    await ensure_default_persona(db)
    target_pid = persona_id if persona_id is not None else await resolve_active_persona_id(db)
    row = await (await db.execute("SELECT id, name, content_md FROM personas WHERE id = ?", (target_pid,))).fetchone()
    if row is None:
        row = await (
            await db.execute("SELECT id, name, content_md FROM personas WHERE is_active = 1 LIMIT 1")
        ).fetchone()
    if row is None:
        return 1, "W.A.S.A.T.", "You are a warm, thoughtful life companion."
    p_name = str(row["name"])
    user_name, bot_name = await load_persona_var_values(db, fallback_bot_name=p_name)
    rendered_md = render_persona_placeholders(
        str(row["content_md"]), user_name=user_name, bot_name=bot_name
    )
    return int(row["id"]), p_name, rendered_md


async def generate_monthly_report(
    db: aiosqlite.Connection,
    month_str: str,
    push: bool = False,
    *,
    persona_id: int | None = None,
    bypass_cache: bool = False,
) -> MonthlyReportResponse:
    """Generate, persist (UPSERT preserving reflection_json), and optionally push monthly report."""
    locked_pid, persona_name, persona_md = await _resolve_persona_meta(db, persona_id)
    user_name, bot_name = await load_persona_var_values(db, fallback_bot_name=persona_name)
    metrics = await aggregate_monthly_metrics(db, month_str, bypass_cache=bypass_cache)
    raw_summary = await generate_llm_summary_md(db, metrics, persona_md=persona_md)
    summary_md = render_persona_placeholders(raw_summary, user_name=user_name, bot_name=bot_name)
    now_iso = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")

    cur = await db.execute(
        """
        INSERT INTO monthly_reports (report_month, metrics_json, summary_md, persona_id, generated_at, pushed_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(report_month) DO UPDATE SET
            metrics_json = excluded.metrics_json,
            summary_md = excluded.summary_md,
            persona_id = excluded.persona_id,
            generated_at = excluded.generated_at,
            pushed_at = COALESCE(monthly_reports.pushed_at, excluded.pushed_at)
        RETURNING id, report_month, metrics_json, summary_md, reflection_json, persona_id, generated_at, pushed_at
        """,
        (
            month_str,
            json.dumps(metrics.model_dump(), ensure_ascii=False),
            summary_md,
            locked_pid,
            now_iso,
            now_iso if push else None,
        ),
    )
    row = await cur.fetchone()
    await db.commit()
    assert row is not None
    rep_id = int(row["id"])
    pushed_at = str(row["pushed_at"]) if row["pushed_at"] else None

    if push:
        short_summary = (
            f"📅 **{month_str} 月度生活報表出爐囉！**\n"
            f"• 習慣平均達成率：{metrics.overall_habit_pct}%\n"
            f"• 專注時間：{metrics.focus_stats.total_minutes} 分鐘\n"
            "詳細收支、亮點與助理總結信已更新至系統！"
        )
        notif = await create_notification(
            db,
            source_type="monthly_report",
            source_id=rep_id,
            title=f"{month_str} 月度生活報表",
            message=short_summary,
            avatar_mood="happy",
            ttl_hours=24,
        )
        conv_id, msg_id = await append_proactive_message_to_daily_conversation(
            db, short_summary, persona_id=locked_pid
        )
        await event_bus.publish(
            ProactiveMessageEvent(
                rule_id=0,
                rule_name=f"{month_str} 月度生活報表",
                notification_id=notif.id,
                conversation_id=conv_id,
                message_id=msg_id,
                content=short_summary,
                avatar_mood="happy",
                persona_id=locked_pid,
            )
        )

    return MonthlyReportResponse(
        id=rep_id,
        report_month=month_str,
        metrics=metrics,
        summary_md=summary_md,
        generated_at=str(row["generated_at"]),
        pushed_at=pushed_at,
        persona_id=locked_pid,
        persona_name=persona_name,
        reflection=_parse_reflection(row["reflection_json"]),
        is_december_annual_recommended=month_str.endswith("-12"),
    )


async def save_monthly_reflection(
    db: aiosqlite.Connection,
    month_str: str,
    payload: MonthlyReflectionPayload,
) -> MonthlyReportResponse:
    """Persist user system-correction notes into monthly_reports.reflection_json and sync goal check-ins."""
    refl_str = json.dumps(payload.model_dump(), ensure_ascii=False)
    existing = await (await db.execute("SELECT id FROM monthly_reports WHERE report_month = ?", (month_str,))).fetchone()
    if existing is None:
        metrics = await aggregate_monthly_metrics(db, month_str)
        await db.execute(
            """
            INSERT INTO monthly_reports (report_month, metrics_json, summary_md, reflection_json, generated_at)
            VALUES (?, ?, '', ?, datetime('now'))
            """,
            (month_str, json.dumps(metrics.model_dump(), ensure_ascii=False), refl_str),
        )
    else:
        await db.execute(
            "UPDATE monthly_reports SET reflection_json = ? WHERE report_month = ?",
            (refl_str, month_str),
        )

    for checkin in payload.goal_checkins:
        gid = checkin.get("goal_id")
        if not gid:
            continue
        updates: list[str] = []
        params: list[object] = []
        if checkin.get("status") in ("active", "completed", "adjusted", "dropped"):
            updates.append("status = ?")
            params.append(str(checkin["status"]))
        if "miss_reason" in checkin and checkin["miss_reason"] in (None, "", "optimistic", "priority", "external", "adjusted"):
            updates.append("miss_reason = ?")
            params.append(checkin["miss_reason"] or None)
        if isinstance(checkin.get("reflection_note"), str):
            updates.append("reflection_note = ?")
            params.append(checkin["reflection_note"])
        if updates:
            updates.append("updated_at = datetime('now')")
            params.append(int(gid))
            await db.execute(f"UPDATE review_goals SET {', '.join(updates)} WHERE id = ?", params)

    await db.commit()
    res = await get_monthly_report(db, month_str)
    assert res is not None
    return res


async def get_monthly_report(db: aiosqlite.Connection, month_str: str) -> MonthlyReportResponse | None:
    """Fetch existing monthly report by YYYY-MM (100% compatible with legacy rows)."""
    row = await (await db.execute("SELECT * FROM monthly_reports WHERE report_month = ?", (month_str,))).fetchone()
    if not row:
        return None
    d = dict(row)
    raw_metrics = json.loads(d["metrics_json"])
    metrics = MonthlyReportMetrics(**raw_metrics)
    pid = int(d["persona_id"]) if d.get("persona_id") is not None else None
    pname: str | None = None
    if pid is not None:
        p_row = await (await db.execute("SELECT name FROM personas WHERE id = ?", (pid,))).fetchone()
        pname = str(p_row["name"]) if p_row else None
    return MonthlyReportResponse(
        id=int(d["id"]),
        report_month=str(d["report_month"]),
        metrics=metrics,
        summary_md=str(d["summary_md"]),
        generated_at=str(d["generated_at"]),
        pushed_at=str(d["pushed_at"]) if d.get("pushed_at") else None,
        persona_id=pid,
        persona_name=pname,
        reflection=_parse_reflection(d.get("reflection_json")),
        is_december_annual_recommended=str(d["report_month"]).endswith("-12"),
    )


async def list_monthly_reports(db: aiosqlite.Connection) -> list[MonthlyReportListItem]:
    """List summary info for all generated monthly reports."""
    rows = await (await db.execute("SELECT * FROM monthly_reports ORDER BY report_month DESC")).fetchall()
    items: list[MonthlyReportListItem] = []
    for r in rows:
        d = dict(r)
        raw_metrics = json.loads(d["metrics_json"])
        items.append(
            MonthlyReportListItem(
                id=int(d["id"]),
                report_month=str(d["report_month"]),
                generated_at=str(d["generated_at"]),
                pushed_at=str(d["pushed_at"]) if d.get("pushed_at") else None,
                overall_habit_pct=float(raw_metrics.get("overall_habit_pct", 0.0)),
                firefly_available=bool(raw_metrics.get("firefly_available", False)),
                persona_id=int(d["persona_id"]) if d.get("persona_id") is not None else None,
                has_reflection=bool(d.get("reflection_json")),
            )
        )
    return items
