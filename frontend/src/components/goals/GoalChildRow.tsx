import React from "react";
import { CalendarClock, Check, CheckCircle2, Circle, Flame, Plus, Unlink } from "lucide-react";
import type { ReviewGoalResponse } from "@/api/goalsTypes";
import { GOAL_NATURE_MAP, GOAL_STATUS_BADGE } from "@/components/goals/goalConstants";

interface GoalChildRowProps {
  child: ReviewGoalResponse;
  busyKey: string | null;
  onEdit: (goal: ReviewGoalResponse) => void;
  onToggleComplete: (goal: ReviewGoalResponse) => void;
  onIncrementProgress: (goal: ReviewGoalResponse) => void;
  onLinkSchedule: (goal: ReviewGoalResponse) => void;
  onOpenLinkHabit: (goal: ReviewGoalResponse) => void;
  onUnlinkParent?: (goal: ReviewGoalResponse) => void;
}

export const GoalChildRow: React.FC<GoalChildRowProps> = ({
  child,
  busyKey,
  onEdit,
  onToggleComplete,
  onIncrementProgress,
  onLinkSchedule,
  onOpenLinkHabit,
  onUnlinkParent,
}) => {
  const nat = GOAL_NATURE_MAP[child.goal_nature] ?? GOAL_NATURE_MAP.milestone;
  const st = GOAL_STATUS_BADGE[child.status] ?? GOAL_STATUS_BADGE.active;
  const isDone = child.status === "completed";
  const hs = child.linked_habit_summary;
  const showStepCounter = child.goal_nature === "exploration" || child.progress_target > 1;
  const pct = Math.min(100, Math.round((child.progress_current / Math.max(1, child.progress_target)) * 100));

  return (
    <div
      onClick={() => onEdit(child)}
      className="p-2.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:border-[#D97757]/45 transition cursor-pointer flex flex-wrap items-center justify-between gap-2.5 text-xs"
    >
      <div className="flex items-start gap-2 min-w-0 flex-1">
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            onToggleComplete(child);
          }}
          title={isDone ? "改回進行中" : "標記完成"}
          className={`mt-0.5 shrink-0 transition ${
            isDone
              ? "text-[#4F8A6E] dark:text-[#6EB08F]"
              : "text-[var(--wasat-text-muted)] hover:text-[#4F8A6E]"
          }`}
        >
          {isDone ? <CheckCircle2 className="w-4 h-4" /> : <Circle className="w-4 h-4" />}
        </button>

        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex flex-wrap items-center gap-1.5">
            <span
              className={`font-bold ${
                isDone ? "line-through text-[var(--wasat-text-muted)]" : "text-[var(--wasat-text)]"
              }`}
            >
              {child.title}
            </span>
            <span className={`px-1.5 py-0.5 rounded-md text-[10px] font-bold ${nat.badgeCls}`}>
              {nat.icon} {nat.shortLabel}
            </span>
            {child.status !== "active" && (
              <span className={`px-1.5 py-0.5 rounded-md text-[10px] font-bold ${st.cls}`}>{st.label}</span>
            )}
            {child.check_in_date && (
              <span className="text-[10px] font-mono text-[var(--wasat-text-muted)]">
                回看 {child.check_in_date}
              </span>
            )}
          </div>

          {hs && (
            <div className="flex flex-wrap items-center gap-2 text-[11px] text-[#4F8A6E] dark:text-[#6EB08F] font-semibold">
              <span>
                {hs.icon} {hs.name}
              </span>
              <span className="font-mono text-[#C98A3A] dark:text-[#E5AD61]">
                🔥 連續 {hs.current_streak} {hs.streak_unit === "week" ? "週" : "天"}
              </span>
              {hs.total_target ? (
                <span className="font-mono">
                  {hs.total_progress}/{hs.total_target} {hs.unit} ({hs.progress_pct ?? 0}%)
                </span>
              ) : (
                <span className="text-[10px]">
                  {hs.today_checked_in ? "✓ 今日已打卡" : "今日尚未打卡"}
                </span>
              )}
            </div>
          )}

          {showStepCounter && !hs && (
            <div className="flex items-center gap-2">
              <div className="w-28 h-1.5 rounded-full bg-[#EAE1D3] dark:bg-[#332D28] overflow-hidden">
                <div
                  className="h-full rounded-full bg-[#D4954A] dark:bg-[#E5AD61] transition-all"
                  style={{ width: `${pct}%` }}
                />
              </div>
              <span className="text-[10px] font-mono text-[var(--wasat-text-muted)]">
                {child.progress_current} / {child.progress_target}
              </span>
            </div>
          )}
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-1.5 shrink-0" onClick={(e) => e.stopPropagation()}>
        {showStepCounter && !isDone && (
          <button
            type="button"
            disabled={busyKey === `inc-${child.id}`}
            onClick={() => onIncrementProgress(child)}
            className="inline-flex items-center gap-0.5 px-2 py-1 rounded-lg bg-[#D4954A]/15 hover:bg-[#D4954A]/25 text-[#A46B22] dark:text-[#E5AD61] text-[11px] font-bold"
          >
            <Plus className="w-3 h-3" />
            <span>{child.goal_nature === "exploration" ? "+1 體驗" : "+1 進度"}</span>
          </button>
        )}

        {child.linked_schedule_id ? (
          <span className="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-[#4F8A6E]/12 text-[#4F8A6E] dark:text-[#6EB08F] text-[10px] font-bold">
            <Check className="w-3 h-3" />
            <span>已排回看</span>
          </span>
        ) : (
          <button
            type="button"
            disabled={busyKey === `sched-${child.id}`}
            onClick={() => onLinkSchedule(child)}
            title="寫入回看提醒"
            className="p-1.5 rounded-lg border border-[var(--wasat-border)] hover:border-[#4F8A6E] text-[var(--wasat-text-muted)] hover:text-[#4F8A6E]"
          >
            <CalendarClock className="w-3.5 h-3.5" />
          </button>
        )}

        {!child.linked_habit_id && (
          <button
            type="button"
            onClick={() => onOpenLinkHabit(child)}
            title="關聯既有或新建習慣"
            className="p-1.5 rounded-lg border border-[var(--wasat-border)] hover:border-[#D97757] text-[var(--wasat-text-muted)] hover:text-[#D97757]"
          >
            <Flame className="w-3.5 h-3.5" />
          </button>
        )}

        {onUnlinkParent && (
          <button
            type="button"
            onClick={() => onUnlinkParent(child)}
            title="移出此母目標（恢復為獨立目標）"
            className="p-1.5 rounded-lg border border-[var(--wasat-border)] hover:border-amber-600 text-[var(--wasat-text-muted)] hover:text-amber-700"
          >
            <Unlink className="w-3.5 h-3.5" />
          </button>
        )}
      </div>
    </div>
  );
};
