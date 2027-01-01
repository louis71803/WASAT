import React from "react";
import { BookHeart, Clock, Compass, Flame, Mail, PieChart } from "lucide-react";
import type { AnnualReviewResponse } from "@/api/annualReview";
import { SimpleMarkdown } from "@/components/common/SimpleMarkdown";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { ReviewFinanceCharts } from "@/components/reports/ReviewFinanceCharts";

interface AnnualReportSummaryProps {
  review: AnnualReviewResponse;
  onOpenInvestments: () => void;
}

const DIM_META: ReadonlyArray<{ key: "work_study" | "health_energy" | "relationships" | "self_investment"; label: string }> = [
  { key: "work_study", label: "工作與學業" },
  { key: "health_energy", label: "健康與能量" },
  { key: "relationships", label: "關係與連結" },
  { key: "self_investment", label: "自我投資與資源" },
];

export const AnnualReportSummary: React.FC<AnnualReportSummaryProps> = ({
  review,
  onOpenInvestments,
}) => {
  const { stats, ai_summary: ai } = review;
  const focus = stats.focus;
  const habits = stats.habits;
  const diary = stats.diary;
  const schedules = stats.schedules;
  const finance = stats.finance;

  const topMood = Object.entries(diary?.mood_counts ?? {}).sort((a, b) => b[1] - a[1])[0];
  const quarters = ai.quarterly_highlights ?? {};
  const dimensions = ai.dimensions ?? {};

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
        <WarmInteractiveCard glowTone="terracotta" padding="sm">
          <div className="flex items-center gap-1.5 text-[var(--wasat-text-muted)] font-bold mb-1">
            <Clock className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
            <span>年度專注投入</span>
          </div>
          <div className="text-xl font-extrabold font-mono text-[#D97757] dark:text-[#E88D6D]">
            {focus?.total_hours ?? 0} <span className="text-xs font-normal">小時</span>
          </div>
          <p className="text-[10px] text-[var(--wasat-text-muted)] mt-0.5">
            共 {focus?.total_sessions ?? 0} 次番茄鐘（{focus?.total_minutes ?? 0} 分鐘）
          </p>
        </WarmInteractiveCard>

        <WarmInteractiveCard glowTone="sage" padding="sm">
          <div className="flex items-center gap-1.5 text-[var(--wasat-text-muted)] font-bold mb-1">
            <Flame className="w-3.5 h-3.5 text-[#4F8A6E] dark:text-[#6EB08F]" />
            <span>習慣活躍天數</span>
          </div>
          <div className="text-xl font-extrabold font-mono text-[#4F8A6E] dark:text-[#6EB08F]">
            {habits?.active_days ?? 0} <span className="text-xs font-normal">天</span>
          </div>
          <p className="text-[10px] text-[var(--wasat-text-muted)] mt-0.5">
            最長連續 {habits?.longest_streak ?? 0} 天 · 累計 {habits?.total_checkins ?? 0} 次打卡
          </p>
        </WarmInteractiveCard>

        <WarmInteractiveCard glowTone="amber" padding="sm">
          <div className="flex items-center gap-1.5 text-[var(--wasat-text-muted)] font-bold mb-1">
            <BookHeart className="w-3.5 h-3.5 text-[#D4954A] dark:text-[#E0A95C]" />
            <span>日記與心境</span>
          </div>
          <div className="text-xl font-extrabold font-mono text-[var(--wasat-text)]">
            {diary?.total_entries ?? 0} <span className="text-xs font-normal">篇</span>
          </div>
          <p className="text-[10px] text-[var(--wasat-text-muted)] mt-0.5">
            {topMood ? `主要心情：${topMood[0]} (${topMood[1]} 篇)` : "尚無日記紀錄"}
          </p>
        </WarmInteractiveCard>

        <WarmInteractiveCard glowTone="neutral" padding="sm">
          <div className="flex items-center gap-1.5 text-[var(--wasat-text-muted)] font-bold mb-1">
            <PieChart className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
            <span>排程與完成</span>
          </div>
          <div className="text-xl font-extrabold font-mono text-[var(--wasat-text)]">
            {schedules?.completed_items ?? 0}{" "}
            <span className="text-xs font-normal text-[var(--wasat-text-muted)]">
              / {schedules?.total_items ?? 0}
            </span>
          </div>
          <p className="text-[10px] text-[var(--wasat-text-muted)] mt-0.5 truncate">
            {schedules?.categories?.[0]
              ? `最常投入：${schedules.categories[0].category} (${schedules.categories[0].pct}%)`
              : "尚無行程紀錄"}
          </p>
        </WarmInteractiveCard>
      </div>

      <ReviewFinanceCharts
        title={`${review.review_year} 年度整合財報與 12 個月趨勢`}
        fireflyAvailable={Boolean(finance?.firefly_available)}
        consolidated={finance?.consolidated ?? null}
        trendSeries={finance?.monthly_series ?? []}
        currencyStats={finance?.currency_totals ?? []}
        topCategoriesBase={finance?.top_categories_base ?? []}
        investments={finance?.investments ?? []}
        onOpenInvestments={onOpenInvestments}
      />

      <WarmInteractiveCard glowTone="neutral" padding="md">
        <div className="space-y-4">
          <div className="flex items-center gap-2 font-extrabold text-sm text-[var(--wasat-text)]">
            <Compass className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
            <span>四季脈絡與四維深度盤點</span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 text-xs">
            {(["Q1", "Q2", "Q3", "Q4"] as const).map((q) => {
              const text = (quarters[q] ?? "").trim();
              return (
                <div
                  key={q}
                  className="p-3 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 space-y-1"
                >
                  <div className="font-mono font-extrabold text-[#D97757] dark:text-[#E88D6D]">{q}</div>
                  <p className={`text-[12px] leading-relaxed ${text ? "text-[var(--wasat-text)]" : "italic text-[var(--wasat-text-muted)]"}`}>
                    {text || "此季度尚無顯著紀錄或留白。"}
                  </p>
                </div>
              );
            })}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
            {DIM_META.map(({ key, label }) => (
              <div
                key={key}
                className="p-3.5 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] space-y-1"
              >
                <div className="font-extrabold text-[var(--wasat-text)]">{label}</div>
                <p className="text-[12px] leading-relaxed text-[var(--wasat-text-muted)]">
                  {dimensions[key] || "尚無足夠資料可盤點。"}
                </p>
              </div>
            ))}
          </div>

          {(ai.goals_review || (ai.recurring_patterns && ai.recurring_patterns.length > 0)) && (
            <div className="p-3.5 rounded-2xl border border-dashed border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 space-y-2 text-xs">
              {ai.goals_review && (
                <div>
                  <span className="font-bold text-[var(--wasat-text)]">目標對照：</span>
                  <span className="text-[var(--wasat-text-muted)]">{ai.goals_review}</span>
                </div>
              )}
              {ai.recurring_patterns && ai.recurring_patterns.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="font-bold text-[var(--wasat-text)]">反覆出現的生活線索：</span>
                  {ai.recurring_patterns.map((p, idx) => (
                    <span
                      key={idx}
                      className="px-2.5 py-0.5 rounded-full bg-[var(--wasat-surface)] border border-[var(--wasat-border)] text-[11px] text-[var(--wasat-text)]"
                    >
                      {p}
                    </span>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </WarmInteractiveCard>

      {review.companion_letter && (
        <WarmInteractiveCard glowTone="amber" padding="md">
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-dashed border-[var(--wasat-border)]">
              <div className="flex items-center gap-2 font-extrabold text-sm text-[var(--wasat-text)]">
                <Mail className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
                <span>夥伴年度總結信</span>
                {review.persona_name && (
                  <span className="px-2 py-0.5 rounded-full bg-[var(--wasat-accent-soft)] text-[11px] font-bold text-[#C46344] dark:text-[#E88D6D]">
                    {review.persona_name}
                  </span>
                )}
              </div>
              <span className="text-[11px] font-mono text-[var(--wasat-text-muted)]">
                更新於 {review.generated_at}
              </span>
            </div>

            <SimpleMarkdown
              content={review.companion_letter}
              className="space-y-2 text-[13px] leading-relaxed text-[var(--wasat-text)]"
            />
          </div>
        </WarmInteractiveCard>
      )}
    </div>
  );
};
