import React, { useState } from "react";
import { CheckCircle2, Circle, MoreVertical, Plus } from "lucide-react";
import type { ReviewGoalResponse } from "@/api/goalsTypes";
import { GoalItemMenu } from "@/components/goals/GoalItemMenu";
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
  onDelete: (goalId: number, cascadeChildren: boolean) => void;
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
  onDelete,
}) => {
  const [menuPos, setMenuPos] = useState<{ x: number; y: number } | null>(null);
  const [confirmDel, setConfirmDel] = useState(false);

  const nat = GOAL_NATURE_MAP[child.goal_nature] ?? GOAL_NATURE_MAP.milestone;
  const st = GOAL_STATUS_BADGE[child.status] ?? GOAL_STATUS_BADGE.active;
  const isDone = child.status === "completed";
  const hs = child.linked_habit_summary;
  const showStepCounter = child.goal_nature === "exploration" || child.progress_target > 1;
  const pct = Math.min(100, Math.round((child.progress_current / Math.max(1, child.progress_target)) * 100));

  const openMenu = (e: React.MouseEvent<HTMLButtonElement>) => {
    e.stopPropagation();
    const rect = e.currentTarget.getBoundingClientRect();
    setMenuPos({ x: rect.right - 186, y: rect.bottom + 6 });
  };

  return (
    <>
      <div
        role="button"
        tabIndex={0}
        onClick={() => onEdit(child)}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            onEdit(child);
          }
        }}
        className="group/child-row p-2.5 rounded-xl bg-[var(--wasat-surface-muted)]/85 border border-[var(--wasat-border)] hover:border-[#D97757]/50 hover:bg-[#D97757]/[0.04] focus:outline-none focus:ring-2 focus:ring-[#D97757]/30 transition-colors cursor-pointer space-y-2 text-xs"
      >
        <div className="flex items-center justify-between gap-2.5">
          <div className="flex items-start gap-2 min-w-0 flex-1">
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onToggleComplete(child);
              }}
              title={isDone ? "改回進行中" : "標記完成"}
              className={`mt-0.5 shrink-0 transition-colors ${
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

          <div className="flex items-center gap-1 shrink-0" onClick={(e) => e.stopPropagation()}>
            {showStepCounter && !isDone && (
              <button
                type="button"
                disabled={busyKey === `inc-${child.id}`}
                onClick={() => onIncrementProgress(child)}
                className="inline-flex items-center gap-0.5 px-2 py-1 rounded-lg bg-[#D4954A]/15 hover:bg-[#D4954A]/25 text-[#A46B22] dark:text-[#E5AD61] text-[11px] font-bold transition-colors"
              >
                <Plus className="w-3 h-3" />
                <span>{child.goal_nature === "exploration" ? "+1 體驗" : "+1 進度"}</span>
              </button>
            )}

            <button
              type="button"
              onClick={openMenu}
              title="子行動選項"
              aria-label={`開啟「${child.title}」選單`}
              className="p-1.5 rounded-lg text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] hover:bg-[#F3ECE1] dark:hover:bg-[#332D28] transition-colors"
            >
              <MoreVertical className="w-4 h-4" />
            </button>
          </div>
        </div>

        {confirmDel && (
          <div
            onClick={(e) => e.stopPropagation()}
            className="p-2.5 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-center justify-between gap-2"
          >
            <span className="font-bold text-rose-700 dark:text-rose-300">
              確認刪除子行動「{child.title}」？
            </span>
            <div className="flex items-center gap-1.5 shrink-0">
              <button
                type="button"
                onClick={() => setConfirmDel(false)}
                className="px-2 py-1 rounded-lg border border-[var(--wasat-border)] bg-[var(--wasat-surface)] text-[11px]"
              >
                取消
              </button>
              <button
                type="button"
                onClick={() => {
                  onDelete(child.id, false);
                  setConfirmDel(false);
                }}
                className="px-2.5 py-1 rounded-lg bg-rose-600 text-white text-[11px] font-bold"
              >
                確認刪除
              </button>
            </div>
          </div>
        )}
      </div>

      {menuPos && (
        <GoalItemMenu
          x={menuPos.x}
          y={menuPos.y}
          isLinkedSchedule={Boolean(child.linked_schedule_id)}
          isLinkedHabit={Boolean(child.linked_habit_id)}
          onEdit={() => onEdit(child)}
          onLinkSchedule={() => onLinkSchedule(child)}
          onOpenLinkHabit={() => onOpenLinkHabit(child)}
          onUnlinkParent={onUnlinkParent ? () => onUnlinkParent(child) : undefined}
          onRequestDelete={() => setConfirmDel(true)}
          onClose={() => setMenuPos(null)}
        />
      )}
    </>
  );
};
