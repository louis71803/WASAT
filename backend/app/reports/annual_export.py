"""Markdown export builder for Annual Reviews."""

from __future__ import annotations

from app.reports.annual_questions import get_question_title_map
from app.reports.annual_schemas import AnnualReviewExportResponse, AnnualReviewResponse


def render_annual_review_markdown(review: AnnualReviewResponse) -> AnnualReviewExportResponse:
    """Render complete annual review, companion letter, handwritten Q&A, synthesis, and goals to Markdown."""
    year = review.review_year
    title_map = get_question_title_map(review_year=year)
    lines = [
        f"# ✨ {year} 年度回顧（{review.start_date} ～ {review.end_date}）",
        "",
        "## 💌 夥伴年度短評信",
        review.companion_letter or "*尚未生成夥伴信*",
        "",
    ]

    fin = review.stats.get("finance") or {}
    cons = fin.get("consolidated") or {}
    if fin.get("firefly_available") and cons:
        bc = cons.get("base_currency", "TWD")
        lines.extend(
            [
                f"## 💰 年度整合財報（折合 {bc}）",
                f"- 總收入：`{cons.get('total_income_base', 0):,.2f} {bc}`",
                f"- 總支出：`{cons.get('total_spent_base', 0):,.2f} {bc}`",
                f"- 淨結餘：`{cons.get('net_savings_base', 0):,.2f} {bc}`",
                f"- 期末總淨資產（含投資）：`{cons.get('total_net_worth_base', 0):,.2f} {bc}`",
                "",
            ]
        )

    dims = review.ai_summary.get("dimensions") or {}
    if isinstance(dims, dict) and dims:
        lines.append("## 🧭 四維生活盤點")
        for key, label in (
            ("work_study", "工作與學業"),
            ("health_energy", "健康與能量"),
            ("relationships", "關係與連結"),
            ("self_investment", "自我投資"),
        ):
            if dims.get(key):
                lines.append(f"- **{label}**：{dims[key]}")
        lines.append("")

    if review.answers:
        lines.append("## ✍️ 慢想自省工作坊筆記")
        for qid, ans in sorted(review.answers.items()):
            title = title_map.get(qid, "")
            header = f"### {qid} {title}".strip()
            lines.append(header)
            lines.append(ans)
            lines.append("")

    if review.reflection_synthesis_md:
        lines.append("## 💡 夥伴提煉線索與下一步")
        lines.append(review.reflection_synthesis_md)
        lines.append("")

    if review.goals_next_year:
        lines.append(f"## 🎯 {year + 1} 跨年目標與實驗")
        for g in review.goals_next_year:
            note = f" — {g.why_note}" if g.why_note else ""
            lines.append(f"- [{g.status}] **{g.title}** ({g.goal_type}){note}")
        lines.append("")

    return AnnualReviewExportResponse(
        review_year=year,
        filename=f"wasat-annual-review-{year}.md",
        markdown="\n".join(lines),
    )
