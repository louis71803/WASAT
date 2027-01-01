import React from "react";
import { BookHeart, CheckCircle2, Clock, Flame, Paperclip } from "lucide-react";
import type { MonthlyReportMetrics } from "@/api/reports";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";

interface Props {
  metrics: MonthlyReportMetrics;
}

export const ReportMetricsCards: React.FC<Props> = ({ metrics }) => {
  const totalCheckins = metrics.habits_stats.reduce((acc, h) => acc + h.actual_count, 0);
  const focusHours = (metrics.focus_stats.total_minutes / 60).toFixed(1);
  const topMood = Object.entries(metrics.diary_summary?.mood_counts ?? {}).sort(
    (a, b) => b[1] - a[1]
  )[0];
  const attTotal = metrics.attachments?.total_count ?? 0;
  const attUnpinned = metrics.attachments?.unpinned_count ?? 0;

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
        <WarmInteractiveCard glowTone="terracotta" padding="sm">
          <div className="flex items-center gap-1.5 text-[var(--wasat-text-muted)] font-bold mb-1">
            <Clock className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
            <span>專注總時數</span>
          </div>
          <div className="text-xl font-extrabold text-[#D97757] dark:text-[#E88D6D] font-mono">
            {focusHours} <span className="text-xs font-normal">小時</span>
          </div>
          <p className="text-[10px] text-[var(--wasat-text-muted)] mt-0.5">
            {metrics.focus_stats.total_minutes} 分鐘 · 共 {metrics.focus_stats.total_sessions} 次番茄鐘
          </p>
        </WarmInteractiveCard>

        <WarmInteractiveCard glowTone="sage" padding="sm">
          <div className="flex items-center gap-1.5 text-[var(--wasat-text-muted)] font-bold mb-1">
            <Flame className="w-3.5 h-3.5 text-[#4F8A6E] dark:text-[#6EB08F]" />
            <span>習慣達成率</span>
          </div>
          <div className="text-xl font-extrabold text-[#4F8A6E] dark:text-[#6EB08F] font-mono">
            {metrics.overall_habit_pct}%
          </div>
          <p className="text-[10px] text-[var(--wasat-text-muted)] mt-0.5">
            共 {metrics.habits_stats.length} 項習慣 · 累計 {totalCheckins} 次達標
          </p>
        </WarmInteractiveCard>

        <WarmInteractiveCard glowTone="amber" padding="sm">
          <div className="flex items-center gap-1.5 text-[var(--wasat-text-muted)] font-bold mb-1">
            <BookHeart className="w-3.5 h-3.5 text-[#D4954A] dark:text-[#E0A95C]" />
            <span>日記與心情</span>
          </div>
          <div className="text-xl font-extrabold text-[var(--wasat-text)] font-mono">
            {metrics.diary_summary?.total_entries ?? 0} <span className="text-xs font-normal">篇</span>
          </div>
          <p className="text-[10px] text-[var(--wasat-text-muted)] mt-0.5">
            {topMood ? `主要心情：${topMood[0]} (${topMood[1]} 篇)` : "本月尚無手寫日記"}
          </p>
        </WarmInteractiveCard>

        <WarmInteractiveCard glowTone="neutral" padding="sm">
          <div className="flex items-center gap-1.5 text-[var(--wasat-text-muted)] font-bold mb-1">
            {attTotal > 0 ? (
              <Paperclip className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
            ) : (
              <CheckCircle2 className="w-3.5 h-3.5 text-[#D4954A] dark:text-[#E0A95C]" />
            )}
            <span>{attTotal > 0 ? "多模態附件摘要" : "排程與待辦完成"}</span>
          </div>
          {attTotal > 0 ? (
            <>
              <div className="text-xl font-extrabold text-[var(--wasat-text)] font-mono">
                {attTotal} <span className="text-xs font-normal">份</span>
              </div>
              <p className="text-[10px] text-[var(--wasat-text-muted)] mt-0.5">
                未釘選 {attUnpinned} 份（滿 30 天自動清原檔）
              </p>
            </>
          ) : (
            <>
              <div className="text-xl font-extrabold text-[var(--wasat-text)] font-mono">
                {metrics.focus_stats.completed_schedules_count +
                  metrics.focus_stats.completed_todos_count}{" "}
                <span className="text-xs font-normal">項</span>
              </div>
              <p className="text-[10px] text-[var(--wasat-text-muted)] mt-0.5">
                行程 {metrics.focus_stats.completed_schedules_count} · 待辦{" "}
                {metrics.focus_stats.completed_todos_count}
              </p>
            </>
          )}
        </WarmInteractiveCard>
      </div>

      {metrics.habits_stats.length > 0 && (
        <WarmInteractiveCard glowTone="sage" padding="md">
          <div className="space-y-3">
            <div className="flex items-center gap-2 font-bold text-xs text-[var(--wasat-text)]">
              <Flame className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" />
              <span>本月習慣達成榜</span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
              {metrics.habits_stats.map((h) => (
                <div
                  key={h.habit_id}
                  className="p-3 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 text-xs flex flex-col justify-between gap-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold flex items-center gap-1.5 text-[var(--wasat-text)] min-w-0">
                      <span>{h.icon}</span>
                      <span className="truncate">{h.name}</span>
                    </span>
                    <span className="font-mono font-extrabold text-[#4F8A6E] dark:text-[#6EB08F] shrink-0">
                      {h.completion_pct}%
                    </span>
                  </div>
                  <div className="w-full h-1.5 rounded-full bg-[var(--wasat-border)] overflow-hidden">
                    <div
                      className="h-full bg-gradient-to-r from-[#4F8A6E] to-[#6EB08F] rounded-full transition-all"
                      style={{ width: `${Math.min(100, h.completion_pct)}%` }}
                    />
                  </div>
                  <div className="text-[10px] text-[var(--wasat-text-muted)] flex justify-between font-mono">
                    <span>{h.frequency_type === "weekly" ? "週目標" : "日目標"}</span>
                    <span>
                      {h.actual_count}/{h.target_count} ({h.target_description})
                    </span>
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
