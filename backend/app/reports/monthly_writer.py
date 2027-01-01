"""Worker LLM monthly companion letter generator and deterministic offline Markdown fallback."""

from __future__ import annotations

import json
import logging

import aiosqlite
from app.llm.base import LLMConfigurationError
from app.llm.factory import get_llm_client_for_role
from app.reports.schemas import MonthlyReportMetrics

logger = logging.getLogger("reports.monthly_writer")


def generate_fallback_summary_md(metrics: MonthlyReportMetrics) -> str:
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
            if f.is_low_base_comparison and f.change_vs_last_month_note:
                diff_str = f"（{f.change_vs_last_month_note}）"
            elif f.change_vs_last_month_pct is not None:
                diff_str = f"（較上月 {f.change_vs_last_month_pct:+}%）"
            else:
                diff_str = ""
            lines.append(f"### 幣別：{f.currency}")
            lines.append(f"- 總支出：`{f.total_spent:,.2f} {f.currency}` {diff_str}")
            lines.append(f"- 總收入：`{f.total_income:,.2f} {f.currency}`")
            lines.append(f"- 淨結餘：`{f.net_savings:,.2f} {f.currency}`")
            if f.top_categories:
                cats = ", ".join(f"{c['name']} ({c['pct']}%)" for c in f.top_categories)
                lines.append(f"- 前幾大支出分類：{cats}")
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


async def generate_llm_summary_md(
    db: aiosqlite.Connection,
    metrics: MonthlyReportMetrics,
    *,
    persona_md: str,
) -> str:
    """Prompt the Worker LLM with pre-computed metrics (LLM NEVER computes math or FX)."""
    sys_prompt = (
        f"{persona_md}\n\n"
        "## Monthly Report Task\n"
        "你是使用者的貼身生活助理。請閱讀下方的結構化月度數據（所有金額、匯率與比例已由系統精算完成），"
        "撰寫一篇有溫度、具體且聚焦「修正生活系統」的「月度總結信」。\n"
        "要求：\n"
        "1. 使用清晰的 Markdown 標題、粗體與項目符號。\n"
        "2. 嚴禁自行重新加減乘除或捏造數字，只引用已算好的數據做語意點評。\n"
        "3. 點評財務節奏、專注與習慣亮點、行政雜務清點與下月硬期限。\n"
        "4. 結尾給出 1～2 點下個月切實可行的系統微調小建議，語氣遵循人設與使用者語言。"
    )
    att_info = metrics.attachments or {}
    if int(att_info.get("unpinned_count", 0)) > 0:
        sys_prompt += (
            "\n5. 本月存在未釘選的圖片／PDF 附件（請參考 metrics.attachments）。"
            "請在月報結尾用自然溫和的夥伴語氣提醒使用者：「上個月共有 N 份未釘選檔案（按分類簡述），"
            "滿 30 天後將自動清理原檔（文字筆記會永久保留）；如果有哪幾份很重要不能刪，直接告訴我我就幫你釘選保護喔！」"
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
    return generate_fallback_summary_md(metrics)
