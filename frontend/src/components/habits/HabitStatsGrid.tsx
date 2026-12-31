import React from "react";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";

export interface HabitStatsSummary {
  totalDaily: number;
  completedDaily: number;
  dailyRate: number;
  totalWeekly: number;
  completedWeekly: number;
  weeklyRate: number;
}

interface Props {
  stats: HabitStatsSummary;
  activeDays: number;
  maxStreak: number;
}

export const HabitStatsGrid: React.FC<Props> = ({ stats, activeDays, maxStreak }) => {
  return (
    <div data-tour-id="habits-stats" className="grid grid-cols-2 sm:grid-cols-4 gap-4">
      <WarmInteractiveCard glowTone="sage" padding="md">
        <span className="text-[11px] text-[var(--wasat-text-muted)] font-semibold">
          今日每日習慣完成率
        </span>
        <div className="flex items-baseline gap-1 mt-1">
          <span className="text-2xl font-extrabold font-mono text-[#4F8A6E] dark:text-[#6EB08F]">
            {stats.dailyRate}%
          </span>
          <span className="text-xs text-[var(--wasat-text-muted)]">
            ({stats.completedDaily}/{stats.totalDaily})
          </span>
        </div>
      </WarmInteractiveCard>

      <WarmInteractiveCard glowTone="neutral" padding="md">
        <span className="text-[11px] text-[var(--wasat-text-muted)] font-semibold">
          本週彈性習慣達標
        </span>
        <div className="flex items-baseline gap-1 mt-1">
          <span className="text-2xl font-extrabold font-mono text-[var(--wasat-text)]">
            {stats.completedWeekly} / {stats.totalWeekly}
          </span>
          <span className="text-xs text-[var(--wasat-text-muted)]">({stats.weeklyRate}%)</span>
        </div>
      </WarmInteractiveCard>

      <WarmInteractiveCard glowTone="terracotta" padding="md">
        <span className="text-[11px] text-[var(--wasat-text-muted)] font-semibold">
          年度活躍天數
        </span>
        <div className="flex items-baseline gap-1 mt-1">
          <span className="text-2xl font-extrabold font-mono text-[#D97757] dark:text-[#E88D6D]">
            {activeDays}
          </span>
          <span className="text-xs text-[var(--wasat-text-muted)]">天 / 365天</span>
        </div>
      </WarmInteractiveCard>

      <WarmInteractiveCard glowTone="amber" padding="md">
        <span className="text-[11px] text-[var(--wasat-text-muted)] font-semibold">
          最長連續紀錄
        </span>
        <div className="flex items-baseline gap-1 mt-1">
          <span className="text-2xl font-extrabold font-mono text-amber-600 dark:text-amber-400">
            {maxStreak}
          </span>
          <span className="text-xs text-[var(--wasat-text-muted)]">天</span>
        </div>
      </WarmInteractiveCard>
    </div>
  );
};
