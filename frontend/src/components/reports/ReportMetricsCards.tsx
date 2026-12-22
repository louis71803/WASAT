import React from "react";
import type { MonthlyReportMetrics } from "@/api/reports";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { DollarSign, Clock, Flame, Smile, CheckCircle2 } from "lucide-react";

interface Props {
  metrics: MonthlyReportMetrics;
}

export const ReportMetricsCards: React.FC<Props> = ({ metrics }) => {
  return (
    <div className="space-y-4">
      {/* Overview Top Stats */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
        <WarmInteractiveCard glowTone="sage" padding="sm">
          <div className="flex items-center gap-1.5 text-[var(--wasat-text-muted)] font-bold mb-1">
            <Flame className="w-3.5 h-3.5 text-[#4F8A6E] dark:text-[#6EB08F]" />
            <span>習慣平均達成率</span>
          </div>
          <div className="text-xl font-extrabold text-[#4F8A6E] dark:text-[#6EB08F] font-mono">
            {metrics.overall_habit_pct}%
          </div>
        </WarmInteractiveCard>

        <WarmInteractiveCard glowTone="terracotta" padding="sm">
          <div className="flex items-center gap-1.5 text-[var(--wasat-text-muted)] font-bold mb-1">
            <Clock className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
            <span>專注總時間</span>
          </div>
          <div className="text-xl font-extrabold text-[#D97757] dark:text-[#E88D6D] font-mono">
            {metrics.focus_stats.total_minutes} <span className="text-xs font-normal">分鐘</span>
          </div>
          <p className="text-[10px] text-[var(--wasat-text-muted)] mt-0.5">
            共 {metrics.focus_stats.total_sessions} 次番茄鐘
          </p>
        </WarmInteractiveCard>

        <WarmInteractiveCard glowTone="amber" padding="sm">
          <div className="flex items-center gap-1.5 text-[var(--wasat-text-muted)] font-bold mb-1">
            <CheckCircle2 className="w-3.5 h-3.5 text-amber-600 dark:text-amber-400" />
            <span>排程與待辦完成</span>
          </div>
          <div className="text-xl font-extrabold text-amber-700 dark:text-amber-400 font-mono">
            {metrics.focus_stats.completed_schedules_count + metrics.focus_stats.completed_todos_count} <span className="text-xs font-normal">項</span>
          </div>
          <p className="text-[10px] text-[var(--wasat-text-muted)] mt-0.5">
            行程 {metrics.focus_stats.completed_schedules_count} · 待辦 {metrics.focus_stats.completed_todos_count}
          </p>
        </WarmInteractiveCard>

        <WarmInteractiveCard glowTone="neutral" padding="sm">
          <div className="flex items-center gap-1.5 text-[var(--wasat-text-muted)] font-bold mb-1">
            <Smile className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
            <span>日記篇數</span>
          </div>
          <div className="text-xl font-extrabold text-[var(--wasat-text)] font-mono">
            {metrics.diary_summary?.total_entries ?? 0} <span className="text-xs font-normal">篇</span>
          </div>
        </WarmInteractiveCard>
      </div>

      {/* Multi-Currency Financial Cards (Zero cross-currency mixing) */}
      {metrics.firefly_available && metrics.financial_stats.length > 0 && (
        <WarmInteractiveCard glowTone="terracotta" padding="md">
          <div className="space-y-3">
          <div className="flex items-center gap-2 font-bold text-xs text-[var(--wasat-text)]">
            <DollarSign className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" />
            <span>財務收支明細（依幣別獨立統計）</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {metrics.financial_stats.map((f) => (
              <div
                key={f.currency}
                className="p-3 rounded-lg border border-slate-100 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/30 text-xs space-y-2"
              >
                <div className="flex items-center justify-between font-bold">
                  <span className="text-sm font-extrabold font-mono text-slate-900 dark:text-slate-100">
                    {f.currency}
                  </span>
                  {f.change_vs_last_month_pct !== null && f.change_vs_last_month_pct !== undefined && (
                    <span
                      className={`text-[10px] px-1.5 py-0.5 rounded font-mono ${
                        f.change_vs_last_month_pct > 0
                          ? "bg-rose-50 text-rose-600 dark:bg-rose-950/60"
                          : "bg-emerald-50 text-emerald-600 dark:bg-emerald-950/60"
                      }`}
                    >
                      較上月 {f.change_vs_last_month_pct > 0 ? `+${f.change_vs_last_month_pct}` : f.change_vs_last_month_pct}%
                    </span>
                  )}
                </div>

                <div className="grid grid-cols-3 gap-1 font-mono text-[11px]">
                  <div>
                    <span className="text-[10px] text-slate-400 block">總支出</span>
                    <span className="font-bold text-rose-600">{f.total_spent.toLocaleString()}</span>
                  </div>
                  <div>
                    <span className="text-[10px] text-slate-400 block">總收入</span>
                    <span className="font-bold text-emerald-600">{f.total_income.toLocaleString()}</span>
                  </div>
                  <div>
                    <span className="text-[10px] text-slate-400 block">淨結餘</span>
                    <span className="font-bold text-[#D97757] dark:text-[#E88D6D]">{f.net_savings.toLocaleString()}</span>
                  </div>
                </div>

                {f.top_categories.length > 0 && (
                  <div className="pt-1.5 border-t border-slate-200/60 dark:border-slate-700/60 space-y-1">
                    <span className="text-[10px] text-slate-400 font-semibold">前四大支出分類：</span>
                    <div className="space-y-1">
                      {f.top_categories.map((c) => (
                        <div key={c.name} className="flex justify-between text-[10px]">
                          <span className="text-slate-600 dark:text-slate-300 truncate">{c.name}</span>
                          <span className="font-mono text-slate-400">{c.amount.toLocaleString()} ({c.pct}%)</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
          </div>
        </WarmInteractiveCard>
      )}

      {/* Habits Progress breakdown */}
      {metrics.habits_stats.length > 0 && (
        <WarmInteractiveCard glowTone="sage" padding="md">
          <div className="space-y-3">
          <div className="flex items-center gap-2 font-bold text-xs text-[var(--wasat-text)]">
            <Flame className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" />
            <span>習慣達成榜</span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2.5">
            {metrics.habits_stats.map((h) => (
              <div
                key={h.habit_id}
                className="p-2.5 rounded-lg border border-slate-100 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/30 text-xs flex flex-col justify-between gap-2"
              >
                <div className="flex items-center justify-between">
                  <span className="font-bold flex items-center gap-1.5">
                    <span>{h.icon}</span>
                    <span className="truncate">{h.name}</span>
                  </span>
                  <span className="font-mono font-extrabold text-emerald-600">{h.completion_pct}%</span>
                </div>
                <div className="w-full h-1.5 rounded-full bg-slate-200 dark:bg-slate-700 overflow-hidden">
                  <div
                    className="h-full bg-emerald-500 rounded-full transition-all"
                    style={{ width: `${Math.min(100, h.completion_pct)}%` }}
                  />
                </div>
                <div className="text-[10px] text-slate-400 flex justify-between font-mono">
                  <span>{h.frequency_type === "weekly" ? "週目標" : "日目標"}</span>
                  <span>{h.actual_count}/{h.target_count} ({h.target_description})</span>
                </div>
              </div>
            ))}
          </div>
          </div>
        </WarmInteractiveCard>
      )}
    </div>
  );
};
