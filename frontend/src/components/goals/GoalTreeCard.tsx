import React, { useState } from "react";
import {
  CalendarClock,
  Check,
  ChevronDown,
  ChevronRight,
  Flame,
  FolderInput,
  History,
  Plus,
  Trash2,
} from "lucide-react";
import type { ReviewGoalResponse } from "@/api/goalsTypes";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { GoalChildRow } from "@/components/goals/GoalChildRow";
import { GoalTreeCardPanels } from "@/components/goals/GoalTreeCardPanels";
import {
  GOAL_NATURE_MAP,
  GOAL_STATUS_BADGE,
  LIFE_DOMAIN_MAP,
} from "@/components/goals/goalConstants";

interface GoalTreeCardProps {
  goal: ReviewGoalResponse;
  availableParents: ReviewGoalResponse[];
  defaultExpanded?: boolean;
  busyKey: string | null;
  onEdit: (goal: ReviewGoalResponse) => void;
  onAddChild: (parent: ReviewGoalResponse) => void;
  onToggleComplete: (goal: ReviewGoalResponse) => void;
  onIncrementProgress: (goal: ReviewGoalResponse) => void;
  onAssignParent: (goalId: number, parentId: number | null) => void;
  onLinkSchedule: (goal: ReviewGoalResponse) => void;
  onOpenLinkHabit: (goal: ReviewGoalResponse) => void;
  onDelete: (goalId: number, cascadeChildren: boolean) => void;
}

export const GoalTreeCard: React.FC<GoalTreeCardProps> = ({
  goal,
  availableParents,
  defaultExpanded = false,
  busyKey,
  onEdit,
  onAddChild,
  onToggleComplete,
  onIncrementProgress,
  onAssignParent,
  onLinkSchedule,
  onOpenLinkHabit,
  onDelete,
}) => {
  const children = goal.children ?? [];
  const [expanded, setExpanded] = useState(defaultExpanded);
  const [showLog, setShowLog] = useState(false);
  const [showAssign, setShowAssign] = useState(false);
  const [confirmDel, setConfirmDel] = useState(false);
  const [cascadeDel, setCascadeDel] = useState(false);

  const dom = LIFE_DOMAIN_MAP[goal.life_domain] ?? LIFE_DOMAIN_MAP.self_growth;
  const nat = GOAL_NATURE_MAP[goal.goal_nature] ?? GOAL_NATURE_MAP.milestone;
  const st = GOAL_STATUS_BADGE[goal.status] ?? GOAL_STATUS_BADGE.active;
  const doneChildren = children.filter((c) => c.status === "completed").length;
  const canAssignToParent = children.length === 0 && availableParents.some((p) => p.id !== goal.id);
  const hs = goal.linked_habit_summary;

  return (
    <WarmInteractiveCard
      glowTone={goal.status === "completed" ? "sage" : children.length > 0 ? "terracotta" : "amber"}
      padding="md"
    >
      <div className="space-y-3 text-xs">
        <div
          onClick={() => (children.length > 0 ? setExpanded((p) => !p) : onEdit(goal))}
          className="flex flex-wrap items-start justify-between gap-3 cursor-pointer"
        >
          <div className="flex items-start gap-2 min-w-0 flex-1">
            {children.length > 0 && (
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  setExpanded((p) => !p);
                }}
                className="mt-0.5 p-0.5 rounded-lg text-[var(--wasat-text-muted)] hover:bg-[var(--wasat-surface-muted)]"
                aria-label={expanded ? "收合子行動" : "展開子行動"}
              >
                {expanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
              </button>
            )}
            <div className="space-y-1 min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-1.5">
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    onEdit(goal);
                  }}
                  className="font-extrabold text-sm text-[var(--wasat-text)] hover:text-[#D97757] dark:hover:text-[#E88D6D] text-left"
                >
                  {goal.title}
                </button>
                <span className={`px-2 py-0.5 rounded-lg text-[10px] font-bold ${dom.badgeCls}`}>
                  {dom.icon} {dom.label}
                </span>
                <span className={`px-2 py-0.5 rounded-lg text-[10px] font-bold ${nat.badgeCls}`}>
                  {nat.icon} {nat.shortLabel}
                </span>
                <span className={`px-2 py-0.5 rounded-lg text-[10px] font-bold ${st.cls}`}>{st.label}</span>
                {children.length > 0 && (
                  <span className="px-2 py-0.5 rounded-lg bg-[var(--wasat-surface-muted)] text-[10px] font-mono font-bold text-[var(--wasat-text-muted)]">
                    子行動 {doneChildren}/{children.length}
                  </span>
                )}
                {goal.check_in_date && (
                  <span className="text-[10px] font-mono text-[var(--wasat-text-muted)]">
                    回看 {goal.check_in_date}
                  </span>
                )}
              </div>

              {goal.why_note && (
                <p className="text-[11px] text-[var(--wasat-text-muted)] line-clamp-2">{goal.why_note}</p>
              )}

              {hs && (
                <div className="flex flex-wrap items-center gap-2 text-[11px] font-semibold text-[#4F8A6E] dark:text-[#6EB08F]">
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
                  ) : null}
                </div>
              )}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-1.5 shrink-0" onClick={(e) => e.stopPropagation()}>
            {goal.goal_nature === "exploration" && goal.status !== "completed" && (
              <button
                type="button"
                disabled={busyKey === `inc-${goal.id}`}
                onClick={() => onIncrementProgress(goal)}
                className="px-2.5 py-1 rounded-xl bg-[#D4954A]/15 hover:bg-[#D4954A]/25 text-[#A46B22] dark:text-[#E5AD61] font-bold text-[11px]"
              >
                +1 體驗 ({goal.progress_current}/{goal.progress_target})
              </button>
            )}

            <button
              type="button"
              onClick={() => onAddChild(goal)}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:border-[#D97757] text-[11px] font-semibold"
            >
              <Plus className="w-3 h-3 text-[#D97757]" />
              <span>子行動</span>
            </button>

            {goal.linked_schedule_id ? (
              <span className="inline-flex items-center gap-1 px-2 py-1 rounded-xl bg-[#4F8A6E]/12 text-[#4F8A6E] dark:text-[#6EB08F] text-[11px] font-bold">
                <Check className="w-3 h-3" />
                <span>已排回看</span>
              </span>
            ) : (
              <button
                type="button"
                disabled={busyKey === `sched-${goal.id}`}
                onClick={() => onLinkSchedule(goal)}
                title="寫入回看提醒"
                className="p-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:border-[#4F8A6E] text-[var(--wasat-text-muted)] hover:text-[#4F8A6E]"
              >
                <CalendarClock className="w-3.5 h-3.5" />
              </button>
            )}

            <button
              type="button"
              onClick={() => onOpenLinkHabit(goal)}
              title={goal.linked_habit_id ? "重新關聯習慣" : "關聯既有或新建習慣"}
              className={`p-1.5 rounded-xl border ${
                goal.linked_habit_id
                  ? "border-[#D97757]/40 bg-[var(--wasat-accent-soft)] text-[#D97757]"
                  : "border-[var(--wasat-border)] bg-[var(--wasat-surface)] text-[var(--wasat-text-muted)] hover:border-[#D97757] hover:text-[#D97757]"
              }`}
            >
              <Flame className="w-3.5 h-3.5" />
            </button>

            {canAssignToParent && (
              <button
                type="button"
                onClick={() => setShowAssign((p) => !p)}
                title="歸屬到母目標…"
                className="inline-flex items-center gap-1 px-2 py-1 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:border-[#D4954A] text-[11px] font-semibold text-[var(--wasat-text-muted)]"
              >
                <FolderInput className="w-3 h-3" />
                <span>歸屬</span>
              </button>
            )}

            {goal.adjustment_log.length > 0 && (
              <button
                type="button"
                onClick={() => setShowLog((p) => !p)}
                title="查看慢想修正歷程"
                className="p-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
              >
                <History className="w-3.5 h-3.5" />
              </button>
            )}

            <button
              type="button"
              onClick={() => {
                setConfirmDel((p) => !p);
                setCascadeDel(false);
              }}
              title="刪除目標"
              className="p-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] text-[var(--wasat-text-muted)] hover:text-rose-600 hover:border-rose-400"
            >
              <Trash2 className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        <GoalTreeCardPanels
          goal={goal}
          childrenCount={children.length}
          availableParents={availableParents}
          showAssign={showAssign}
          confirmDel={confirmDel}
          cascadeDel={cascadeDel}
          showLog={showLog}
          onAssignParent={(pid) => {
            onAssignParent(goal.id, pid);
            setShowAssign(false);
          }}
          onChangeCascade={setCascadeDel}
          onCancelDelete={() => setConfirmDel(false)}
          onConfirmDelete={() => {
            onDelete(goal.id, cascadeDel);
            setConfirmDel(false);
          }}
        />

        {expanded && children.length > 0 && (
          <div className="pl-4 border-l-2 border-dashed border-[#D97757]/30 space-y-2 pt-1">
            {children.map((child) => (
              <GoalChildRow
                key={child.id}
                child={child}
                busyKey={busyKey}
                onEdit={onEdit}
                onToggleComplete={onToggleComplete}
                onIncrementProgress={onIncrementProgress}
                onLinkSchedule={onLinkSchedule}
                onOpenLinkHabit={onOpenLinkHabit}
                onUnlinkParent={(c) => onAssignParent(c.id, null)}
              />
            ))}
          </div>
        )}
      </div>
    </WarmInteractiveCard>
  );
};
