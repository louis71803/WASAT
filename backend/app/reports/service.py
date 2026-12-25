"""Business logic for generating monthly reports, invoking Worker LLM, and publishing events."""

import json
import logging
from datetime import UTC, datetime

import aiosqlite
from app.agent.daily_rotation import append_proactive_message_to_daily_conversation
from app.agent.persona import ensure_default_persona, resolve_active_persona_id
from app.core.events import ProactiveMessageEvent, event_bus
from app.llm.base import LLMConfigurationError
from app.llm.factory import get_llm_client_for_role
from app.notifications.service import create_notification
from app.reports.aggregator import aggregate_monthly_metrics
from app.reports.schemas import (
    MonthlyReportListItem,
    MonthlyReportMetrics,
    MonthlyReportResponse,
)

logger = logging.getLogger("reports.service")


def _generate_fallback_summary_md(metrics: MonthlyReportMetrics) -> str:
    """Generate structured markdown summary when LLM is offline or not configured."""
    lines = [
        f"# 📊 {metrics.month} 月度生活與收支總結報表",
        "",
        "## 💡 總覽概況",
        f"- 習慣平均達成率：**{metrics.overall_habit_pct}%**",
        f"- 專注時間：**{metrics.focus_stats.total_minutes} 分鐘**（共 {metrics.focus_stats.total_sessions} 次番茄鐘）",
        f"- 完成事項：排程 {metrics.focus_stats.completed_schedules_count} 項，待辦 {metrics.focus_stats.completed_todos_count} 項",
        "",
    ]

    if metrics.firefly_available and metrics.financial_stats:
        lines.append("## 💰 財務收支回顧")
        for f in metrics.financial_stats:
            diff_str = f"（較上月 {f.change_vs_last_month_pct:+}%）" if f.change_vs_last_month_pct is not None else ""
            lines.append(f"### 幣別：{f.currency}")
            lines.append(f"- 總支出：`{f.total_spent:,.2f} {f.currency}` {diff_str}")
            lines.append(f"- 總收入：`{f.total_income:,.2f} {f.currency}`")
            lines.append(f"- 淨結餘：`{f.net_savings:,.2f} {f.currency}`")
            if f.top_categories:
                cats = ", ".join(f"{c['name']} ({c['pct']}%)" for c in f.top_categories)
                lines.append(f"- 前四大支出分類：{cats}")
            lines.append("")
    else:
        lines.append("## 💰 財務收支回顧\n*Firefly III 服務未連線或無交易紀錄。*\n")

    if metrics.habits_stats:
        lines.append("## 🌱 習慣挑戰回顧")
        for h in metrics.habits_stats:
            lines.append(
                f"- {h.icon} **{h.name}**：達成率 **{h.completion_pct}%**（{h.actual_count}/{h.target_count}，{h.target_description}）"
            )
        lines.append("")

    if metrics.diary_summary:
        d = metrics.diary_summary
        lines.append("## 📓 日記與心境回顧")
        lines.append(f"- 當月共記錄 **{d.get('total_entries', 0)}** 篇日記")
        moods = ", ".join(f"{m}: {cnt}篇" for m, cnt in d.get("mood_counts", {}).items())
        if moods:
            lines.append(f"- 心情分佈：{moods}")
        lines.append("")

    att = metrics.attachments or {}
    if int(att.get("unpinned_count", 0)) > 0:
        unpinned_cnt = int(att["unpinned_count"])
        cats = ", ".join(f"{k}: {v}" for k, v in (att.get("by_category") or {}).items())
        lines.append("## 📎 附件整理與 30 天原檔清理提醒")
        lines.append(
            f"- 上個月共有 **{unpinned_cnt}** 份未釘選檔案（{cats}），滿 30 天後將自動清理實體原檔（文字筆記會永久保留）。"
        )
        lines.append("- 如果有哪幾份很重要不能刪，直接告訴我我就幫你釘選保護喔！")
        lines.append("")

    return "\n".join(lines)


async def _generate_llm_summary_md(
    db: aiosqlite.Connection,
    metrics: MonthlyReportMetrics,
    *,
    persona_id: int | None = None,
) -> str:
    """Prompt the Worker LLM using locked persona and L1 profile to write a warm monthly letter."""
    await ensure_default_persona(db)
    p_row = (
        await (await db.execute("SELECT content_md FROM personas WHERE id = ?", (persona_id,))).fetchone()
        if persona_id is not None
        else None
    )
    if p_row is None:
        p_row = await (await db.execute("SELECT content_md FROM personas WHERE is_active = 1 LIMIT 1")).fetchone()
    persona_md = str(p_row["content_md"]) if p_row else "You are a warm, thoughtful life companion."

    sys_prompt = (
        f"{persona_md}\n\n"
        "## Monthly Report Task\n"
        "你是使用者的貼身生活助理。請閱讀下方的結構化月度數據（收支、專注時間、排程待辦、習慣養成、日記摘錄），"
        "撰寫一篇有溫度、具體且富有生活洞察的「月度總結信」。\n"
        "要求：\n"
        "1. 使用清晰的 Markdown 標題與項目符號。\n"
        "2. 分別點評財務收支（若有）、專注與生產力、習慣挑戰亮點與心情轉折。\n"
        "3. 在結尾給出 1～2 點下個月切實可行的溫馨小建議。\n"
        "4. 語氣遵循人設，跟隨使用者語言，嚴禁捏造數據。"
    )
    att_info = metrics.attachments or {}
    if int(att_info.get("unpinned_count", 0)) > 0:
        sys_prompt += (
            "\n5. 本月存在未釘選的圖片／PDF 附件（請參考 metrics.attachments）。"
            "請在月報結尾用自然溫和的夥伴語氣提醒使用者：「上個月共有 N 份未釘選檔案（按分類簡述），"
            "滿 30 天後將自動清理原檔（文字筆記會永久保留）；如果有哪幾份很重要不能刪，直接告訴我我就幫你釘選保護喔！」"
            "並可順帶列出幾個代表檔名方便使用者回覆。"
        )

    metrics_dump = json.dumps(metrics.model_dump(), ensure_ascii=False, indent=2)
    user_prompt = f"以下是 {metrics.month} 的月度生活總結數據：\n```json\n{metrics_dump}\n```"

    try:
        llm = await get_llm_client_for_role(db, "worker")
        resp = await llm.chat(
            messages=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.7,
        )
        content = resp.content.strip()
        if content:
            return content
    except (LLMConfigurationError, OSError, ValueError, KeyError) as exc:
        logger.warning("LLM offline or failed to generate report, falling back to structured markdown: %s", exc)

    return _generate_fallback_summary_md(metrics)


async def generate_monthly_report(
    db: aiosqlite.Connection,
    month_str: str,
    push: bool = False,
) -> MonthlyReportResponse:
    """Generate, persist (UPSERT), and optionally push monthly report."""
    locked_pid = await resolve_active_persona_id(db)
    metrics = await aggregate_monthly_metrics(db, month_str)
    summary_md = await _generate_llm_summary_md(db, metrics, persona_id=locked_pid)
    now_iso = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")

    cur = await db.execute(
        """
        INSERT INTO monthly_reports (report_month, metrics_json, summary_md, generated_at, pushed_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(report_month) DO UPDATE SET
            metrics_json = excluded.metrics_json,
            summary_md = excluded.summary_md,
            generated_at = excluded.generated_at,
            pushed_at = COALESCE(monthly_reports.pushed_at, excluded.pushed_at)
        RETURNING id, report_month, metrics_json, summary_md, generated_at, pushed_at
        """,
        (
            month_str,
            json.dumps(metrics.model_dump(), ensure_ascii=False),
            summary_md,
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
    )


async def get_monthly_report(
    db: aiosqlite.Connection,
    month_str: str,
) -> MonthlyReportResponse | None:
    """Fetch existing monthly report by YYYY-MM."""
    cur = await db.execute("SELECT * FROM monthly_reports WHERE report_month = ?", (month_str,))
    row = await cur.fetchone()
    if not row:
        return None
    d = dict(row)
    raw_metrics = json.loads(d["metrics_json"])
    metrics = MonthlyReportMetrics(**raw_metrics)
    return MonthlyReportResponse(
        id=int(d["id"]),
        report_month=str(d["report_month"]),
        metrics=metrics,
        summary_md=str(d["summary_md"]),
        generated_at=str(d["generated_at"]),
        pushed_at=str(d["pushed_at"]) if d.get("pushed_at") else None,
    )


async def list_monthly_reports(db: aiosqlite.Connection) -> list[MonthlyReportListItem]:
    """List summary info for all generated monthly reports."""
    cur = await db.execute("SELECT * FROM monthly_reports ORDER BY report_month DESC")
    rows = await cur.fetchall()
    items: list[MonthlyReportListItem] = []
    for r in rows:
        raw_metrics = json.loads(r["metrics_json"])
        items.append(
            MonthlyReportListItem(
                id=int(r["id"]),
                report_month=str(r["report_month"]),
                generated_at=str(r["generated_at"]),
                pushed_at=str(r["pushed_at"]) if r["pushed_at"] else None,
                overall_habit_pct=float(raw_metrics.get("overall_habit_pct", 0.0)),
                firefly_available=bool(raw_metrics.get("firefly_available", False)),
            )
        )
    return items
