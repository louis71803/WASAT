import React from "react";
import type { HabitResponse } from "@/api/habits";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { Flame, CheckCircle2, RotateCcw, Pencil, Trash2, Archive } from "lucide-react";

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
  const isWeekly = habit.frequency_type === "weekly";
  const targetWk = habit.target_per_week || 1;
  const isCompleted = isWeekly
    ? (habit.week_count ?? 0) >= targetWk
    : habit.today_count >= habit.target_per_day;
  const lastLogId = habit.today_log_ids[habit.today_log_ids.length - 1];
  const progressPct = isWeekly
    ? Math.min(100, Math.round(((habit.week_count ?? 0) / targetWk) * 100))
    : Math.min(100, Math.round((habit.today_count / habit.target_per_day) * 100));

  return (
    <WarmInteractiveCard glowTone={isCompleted ? "sage" : "terracotta"} padding="md" className="h-full">
      <div className="flex flex-col justify-between gap-4 h-full">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div
            className="w-10 h-10 rounded-xl flex items-center justify-center text-xl shadow-sm"
            style={{ backgroundColor: `${habit.color}20` }}
          >
            {habit.icon}
          </div>
          <div>
            <h3 className="font-extrabold text-sm text-slate-900 dark:text-slate-100">
              {habit.name}
            </h3>
            <p className="text-[11px] text-slate-400">
              {isWeekly ? `目標：每週 ${targetWk} 天` : `目標：每日 ${habit.target_per_day} ${habit.unit}`}
              {habit.end_date && (
                <span className="ml-1.5 px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-500 font-mono text-[10px]">
                  至 {habit.end_date}
                </span>
              )}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-1">
          <button
            onClick={() => onEdit(habit)}
            title="編輯"
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <Pencil className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={() => onToggleArchive(habit)}
            title="封存"
            className="p-1.5 rounded-lg text-slate-400 hover:text-amber-500 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <Archive className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={() => onDelete(habit.id)}
            title="刪除"
            className="p-1.5 rounded-lg text-slate-400 hover:text-rose-500 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <Trash2 className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      <div className="space-y-2">
        <div className="flex items-center justify-between text-xs font-mono font-bold">
          <span className="text-slate-600 dark:text-slate-300">
            {isWeekly
              ? `本週進度：${habit.week_count ?? 0} / ${targetWk} 天`
              : `今日進度：${habit.today_count} / ${habit.target_per_day} ${habit.unit}`}
          </span>
          <div className="flex items-center gap-1 text-amber-500">
            <Flame className="w-3.5 h-3.5 fill-current" />
            <span>
              {habit.current_streak} {isWeekly ? "週連續" : "天連續"}
            </span>
          </div>
        </div>

        <div className="w-full h-2 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
          <div
            className="h-full rounded-full transition-all duration-300"
            style={{
              width: `${progressPct}%`,
              backgroundColor: habit.color,
            }}
          />
        </div>
      </div>

      <div className="flex items-center gap-2 pt-1 border-t border-dashed border-[var(--wasat-border)]">
        <button
          type="button"
          onClick={() => onQuickLog(habit.id)}
          className={`flex-1 flex items-center justify-center gap-1.5 py-2 rounded-xl text-xs font-bold transition-all ${
            isCompleted
              ? "bg-[#4F8A6E]/15 text-[#4F8A6E] dark:bg-[#6EB08F]/15 dark:text-[#6EB08F] border border-[#4F8A6E]/30"
              : "bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white shadow-sm"
          }`}
        >
          <CheckCircle2 className="w-3.5 h-3.5" />
          <span>{isCompleted ? "已達標 (+1打卡)" : "+1 打卡"}</span>
        </button>

        {lastLogId !== undefined && (
          <button
            type="button"
            onClick={() => onUndoLog(lastLogId)}
            title="撤銷今日最近一筆打卡"
            className="p-2 rounded-xl border border-[var(--wasat-border)] hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/60 dark:hover:text-rose-300 text-[var(--wasat-text-muted)] transition-colors"
          >
            <RotateCcw className="w-3.5 h-3.5" />
          </button>
        )}
      </div>
      </div>
    </WarmInteractiveCard>
  );
};
