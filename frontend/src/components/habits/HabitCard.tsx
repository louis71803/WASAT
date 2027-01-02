import React, { useState } from "react";
import type { HabitResponse } from "@/api/habits";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { HabitItemMenu } from "@/components/habits/HabitItemMenu";
import {
  Archive,
  CheckCircle2,
  Flame,
  MoreVertical,
  NotebookPen,
  RotateCcw,
} from "lucide-react";

interface Props {
  habit: HabitResponse;
  linkedGoalTitle?: string | null;
  onQuickLog: (id: number) => void;
  onOpenQuickLog: (habit: HabitResponse) => void;
  onOpenDetail: (habit: HabitResponse) => void;
  onArchiveCompleted: (habitId: number) => void;
  onUndoLog: (logId: number) => void;
  onEdit: (habit: HabitResponse) => void;
  onToggleArchive: (habit: HabitResponse) => void;
  onDelete: (id: number) => void;
}

export const HabitCard: React.FC<Props> = ({
  habit,
  linkedGoalTitle = null,
  onQuickLog,
  onOpenQuickLog,
  onOpenDetail,
  onArchiveCompleted,
  onUndoLog,
  onEdit,
  onToggleArchive,
  onDelete,
}) => {
  const [menuPos, setMenuPos] = useState<{ x: number; y: number } | null>(null);
  const isDemo = habit.id < 0;
  const isWeekly = habit.frequency_type === "weekly";
  const hasFiniteTotal = Boolean(habit.total_target && habit.total_target > 0);
  const targetWk = habit.target_per_week || 1;
  const todayAmt = habit.today_amount ?? habit.today_count;
  const todayCheckedIn = habit.today_checked_in ?? todayAmt > 0;
  const todayGoalMet = isWeekly
    ? (habit.week_count ?? 0) >= targetWk
    : (habit.today_goal_met ?? todayAmt >= habit.target_per_day);
  const isTotalDone = Boolean(habit.is_total_completed);
  const lastLogId = habit.today_log_ids[habit.today_log_ids.length - 1];

  const effectiveDailyTarget =
    habit.suggested_today && habit.suggested_today > 0 ? habit.suggested_today : habit.target_per_day;
  const progressPct = hasFiniteTotal
    ? Math.min(100, Math.round(habit.progress_pct ?? 0))
    : isWeekly
    ? Math.min(100, Math.round(((habit.week_count ?? 0) / targetWk) * 100))
    : Math.min(100, Math.round((todayAmt / Math.max(1, effectiveDailyTarget)) * 100));

  const useRichModalForCheckin = !isDemo && (habit.target_per_day > 1 || hasFiniteTotal);

  const openMenu = (e: React.MouseEvent<HTMLButtonElement>) => {
    e.stopPropagation();
    const rect = e.currentTarget.getBoundingClientRect();
    setMenuPos({ x: rect.right - 164, y: rect.bottom + 6 });
  };

  const handleCardClick = () => {
    if (isDemo) return;
    onOpenDetail(habit);
  };

  const paceCaption = (() => {
    if (!hasFiniteTotal || isTotalDone) return null;
    if (!todayCheckedIn) {
      if (habit.suggested_today && habit.end_date) {
        return `今日建議 ${habit.suggested_today} ${habit.unit}`;
      }
      if (habit.estimated_finish_date) {
        return `預估完讀 ${habit.estimated_finish_date}`;
      }
      return null;
    }
    if (todayGoalMet) {
      return habit.suggested_tomorrow
        ? `✓ 今日達標 · 明日只需 ${habit.suggested_tomorrow} ${habit.unit}/天`
        : "✓ 今日已達標";
    }
    return habit.suggested_tomorrow
      ? `✓ 今日已打卡（保連勝）· 明日調整為 ${habit.suggested_tomorrow} ${habit.unit}/天`
      : "✓ 今日已打卡（保連勝）";
  })();

  return (
    <>
      <div onClick={handleCardClick} className={isDemo ? "h-full" : "h-full cursor-pointer"}>
        <WarmInteractiveCard
          glowTone={isTotalDone || todayGoalMet ? "sage" : todayCheckedIn ? "amber" : "terracotta"}
          padding="md"
          className="h-full"
        >
          <div className="flex flex-col justify-between gap-3.5 h-full">
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2.5 min-w-0">
                <div
                  className={`w-10 h-10 rounded-xl flex items-center justify-center text-xl shadow-sm shrink-0 border ${
                    isTotalDone || todayGoalMet
                      ? "bg-[#4F8A6E]/[0.14] dark:bg-[#6EB08F]/[0.16] border-[#4F8A6E]/20"
                      : "bg-[#D97757]/[0.12] dark:bg-[#E88D6D]/[0.16] border-[#D97757]/20"
                  }`}
                >
                  {habit.icon}
                </div>
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <h3 className="font-extrabold text-sm text-[var(--wasat-text)] truncate">
                      {habit.name}
                    </h3>
                    {isTotalDone && (
                      <span className="shrink-0 px-1.5 py-0.5 rounded-md bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F] text-[10px] font-extrabold">
                        🎉 已完讀
                      </span>
                    )}
                  </div>
                  <p className="text-[11px] text-[var(--wasat-text-muted)]">
                    {hasFiniteTotal
                      ? `總目標 ${habit.total_target} ${habit.unit}`
                      : isWeekly
                      ? `每週 ${targetWk} 天 · 每次 ${habit.target_per_day} ${habit.unit}`
                      : `每日 ${habit.target_per_day} ${habit.unit}`}
                    {habit.end_date && (
                      <span className="ml-1.5 px-1.5 py-0.5 rounded bg-[var(--wasat-surface-muted)] text-[var(--wasat-text-muted)] font-mono text-[10px]">
                        至 {habit.end_date}
                      </span>
                    )}
                  </p>
                  {linkedGoalTitle && (
                    <span className="mt-1 inline-flex items-center gap-1 max-w-full px-1.5 py-0.5 rounded-md bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D] text-[10px] font-bold truncate">
                      🎯 {linkedGoalTitle}
                    </span>
                  )}
                </div>
              </div>

              <button
                type="button"
                onClick={openMenu}
                title="習慣選項"
                aria-label={`開啟「${habit.name}」選單`}
                className="p-1.5 rounded-lg text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] hover:bg-[#F3ECE1] dark:hover:bg-[#332D28] transition-colors shrink-0"
              >
                <MoreVertical className="w-4 h-4" />
              </button>
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-xs font-mono font-bold">
                <span className="text-[var(--wasat-text)]/85">
                  {hasFiniteTotal
                    ? `${habit.total_progress ?? 0} / ${habit.total_target} ${habit.unit} · ${habit.progress_pct ?? 0}%`
                    : isWeekly
                    ? `本週進度：${habit.week_count ?? 0} / ${targetWk} 天`
                    : `今日進度：${todayAmt} / ${effectiveDailyTarget} ${habit.unit}`}
                </span>
                <div className="flex items-center gap-1 text-[#C98A3A] dark:text-[#E5AD61]">
                  <Flame className="w-3.5 h-3.5 fill-current" />
                  <span>
                    {habit.current_streak} {isWeekly ? "週連續" : "天連續"}
                  </span>
                </div>
              </div>

              <div className="w-full h-2 rounded-full bg-[#EAE1D3] dark:bg-[#332D28] overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all duration-300 ${
                    isTotalDone || todayGoalMet
                      ? "bg-[#4F8A6E] dark:bg-[#6EB08F]"
                      : todayCheckedIn
                      ? "bg-[#D4954A] dark:bg-[#E0A95C]"
                      : "bg-[#D97757] dark:bg-[#E88D6D]"
                  }`}
                  style={{ width: `${progressPct}%` }}
                />
              </div>

              {paceCaption && (
                <p className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">
                  {paceCaption}
                </p>
              )}
            </div>

            <div className="flex items-center gap-1.5 pt-1 border-t border-dashed border-[var(--wasat-border)]">
              {isTotalDone && !habit.archived ? (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    onArchiveCompleted(habit.id);
                  }}
                  className="flex-1 flex items-center justify-center gap-1.5 py-2 rounded-xl text-xs font-bold bg-[#4F8A6E] hover:bg-[#3F745B] text-white shadow-sm transition-all"
                >
                  <Archive className="w-3.5 h-3.5" />
                  <span>📦 封存完讀紀錄</span>
                </button>
              ) : (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    if (useRichModalForCheckin) onOpenQuickLog(habit);
                    else onQuickLog(habit.id);
                  }}
                  className={`flex-1 flex items-center justify-center gap-1.5 py-2 rounded-xl text-xs font-bold transition-all ${
                    todayGoalMet
                      ? "bg-[#4F8A6E]/15 text-[#4F8A6E] dark:bg-[#6EB08F]/15 dark:text-[#6EB08F] border border-[#4F8A6E]/30 hover:bg-[#4F8A6E]/[0.22]"
                      : todayCheckedIn
                      ? "bg-[#D4954A]/15 text-[#B4782C] dark:text-[#E5AD61] border border-[#D4954A]/35 hover:bg-[#D4954A]/25"
                      : "bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white shadow-sm"
                  }`}
                >
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  <span>
                    {useRichModalForCheckin
                      ? todayCheckedIn
                        ? `續記進度 (${todayAmt} ${habit.unit})`
                        : `填量打卡 (${effectiveDailyTarget} ${habit.unit})`
                      : todayGoalMet
                      ? "已達標 (+1 打卡)"
                      : "+1 打卡"}
                  </span>
                </button>
              )}

              {!isDemo && !useRichModalForCheckin && !habit.archived && (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    onOpenQuickLog(habit);
                  }}
                  title="寫筆記並打卡"
                  className="p-2 rounded-xl border border-[var(--wasat-border)] hover:border-[#D97757] hover:text-[#D97757] text-[var(--wasat-text-muted)] transition-colors"
                >
                  <NotebookPen className="w-3.5 h-3.5" />
                </button>
              )}

              {lastLogId !== undefined && (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    onUndoLog(lastLogId);
                  }}
                  title="撤銷今日最近一筆打卡"
                  className="p-2 rounded-xl border border-[var(--wasat-border)] hover:bg-[#C4554D]/10 hover:text-[#C4554D] dark:hover:text-[#E07A73] text-[var(--wasat-text-muted)] transition-colors"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>
        </WarmInteractiveCard>
      </div>

      {menuPos && (
        <HabitItemMenu
          x={menuPos.x}
          y={menuPos.y}
          isArchived={habit.archived}
          onEdit={() => onEdit(habit)}
          onToggleArchive={() => onToggleArchive(habit)}
          onDelete={() => onDelete(habit.id)}
          onClose={() => setMenuPos(null)}
        />
      )}
    </>
  );
};
