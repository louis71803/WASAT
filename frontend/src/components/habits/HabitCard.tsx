import React, { useState } from "react";
import type { HabitResponse } from "@/api/habits";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { HabitItemMenu } from "@/components/habits/HabitItemMenu";
import { Flame, CheckCircle2, RotateCcw, MoreVertical } from "lucide-react";

interface Props {
  habit: HabitResponse;
  onQuickLog: (id: number) => void;
  onUndoLog: (logId: number) => void;
  onEdit: (habit: HabitResponse) => void;
  onToggleArchive: (habit: HabitResponse) => void;
  onDelete: (id: number) => void;
}

export const HabitCard: React.FC<Props> = ({
  habit,
  onQuickLog,
  onUndoLog,
  onEdit,
  onToggleArchive,
  onDelete,
}) => {
  const [menuPos, setMenuPos] = useState<{ x: number; y: number } | null>(null);
  const isWeekly = habit.frequency_type === "weekly";
  const targetWk = habit.target_per_week || 1;
  const isCompleted = isWeekly
    ? (habit.week_count ?? 0) >= targetWk
    : habit.today_count >= habit.target_per_day;
  const lastLogId = habit.today_log_ids[habit.today_log_ids.length - 1];
  const progressPct = isWeekly
    ? Math.min(100, Math.round(((habit.week_count ?? 0) / targetWk) * 100))
    : Math.min(100, Math.round((habit.today_count / habit.target_per_day) * 100));

  const openMenu = (e: React.MouseEvent<HTMLButtonElement>) => {
    e.stopPropagation();
    const rect = e.currentTarget.getBoundingClientRect();
    setMenuPos({ x: rect.right - 164, y: rect.bottom + 6 });
  };

  return (
    <>
      <WarmInteractiveCard glowTone={isCompleted ? "sage" : "terracotta"} padding="md" className="h-full">
        <div className="flex flex-col justify-between gap-4 h-full">
          <div className="flex items-start justify-between gap-2">
            <div className="flex items-center gap-2.5 min-w-0">
              <div
                className={`w-10 h-10 rounded-xl flex items-center justify-center text-xl shadow-sm shrink-0 border ${
                  isCompleted
                    ? "bg-[#4F8A6E]/[0.14] dark:bg-[#6EB08F]/[0.16] border-[#4F8A6E]/20"
                    : "bg-[#D97757]/[0.12] dark:bg-[#E88D6D]/[0.16] border-[#D97757]/20"
                }`}
              >
                {habit.icon}
              </div>
              <div className="min-w-0">
                <h3 className="font-extrabold text-sm text-[var(--wasat-text)] truncate">
                  {habit.name}
                </h3>
                <p className="text-[11px] text-[var(--wasat-text-muted)]">
                  {isWeekly ? `目標：每週 ${targetWk} 天` : `目標：每日 ${habit.target_per_day} ${habit.unit}`}
                  {habit.end_date && (
                    <span className="ml-1.5 px-1.5 py-0.5 rounded bg-[var(--wasat-surface-muted)] text-[var(--wasat-text-muted)] font-mono text-[10px]">
                      至 {habit.end_date}
                    </span>
                  )}
                </p>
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

          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs font-mono font-bold">
              <span className="text-[var(--wasat-text)]/85">
                {isWeekly
                  ? `本週進度：${habit.week_count ?? 0} / ${targetWk} 天`
                  : `今日進度：${habit.today_count} / ${habit.target_per_day} ${habit.unit}`}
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
                  isCompleted
                    ? "bg-[#4F8A6E] dark:bg-[#6EB08F]"
                    : "bg-[#D97757] dark:bg-[#E88D6D]"
                }`}
                style={{ width: `${progressPct}%` }}
              />
            </div>
          </div>

          <div className="flex items-center gap-2 pt-1 border-t border-dashed border-[var(--wasat-border)]">
            <button
              type="button"
              onClick={() => onQuickLog(habit.id)}
              className={`flex-1 flex items-center justify-center gap-1.5 py-2 rounded-xl text-xs font-bold transition-all ${
                isCompleted
                  ? "bg-[#4F8A6E]/15 text-[#4F8A6E] dark:bg-[#6EB08F]/15 dark:text-[#6EB08F] border border-[#4F8A6E]/30 hover:bg-[#4F8A6E]/[0.22]"
                  : "bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white shadow-sm"
              }`}
            >
              <CheckCircle2 className="w-3.5 h-3.5" />
              <span>{isCompleted ? "已達標 (+1 打卡)" : "+1 打卡"}</span>
            </button>

            {lastLogId !== undefined && (
              <button
                type="button"
                onClick={() => onUndoLog(lastLogId)}
                title="撤銷今日最近一筆打卡"
                className="p-2 rounded-xl border border-[var(--wasat-border)] hover:bg-[#C4554D]/10 hover:text-[#C4554D] dark:hover:text-[#E07A73] text-[var(--wasat-text-muted)] transition-colors"
              >
                <RotateCcw className="w-3.5 h-3.5" />
              </button>
            )}
          </div>
        </div>
      </WarmInteractiveCard>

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
