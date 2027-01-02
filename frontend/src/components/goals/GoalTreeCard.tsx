import React, { useState } from "react";
import { ChevronDown, ChevronRight, MoreVertical } from "lucide-react";
import type { ReviewGoalResponse } from "@/api/goalsTypes";
import { GoalChildRow } from "@/components/goals/GoalChildRow";
import { GoalItemMenu } from "@/components/goals/GoalItemMenu";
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
  const [menuPos, setMenuPos] = useState<{ x: number; y: number } | null>(null);
  const [showLog, setShowLog] = useState(false);
  const [showAssign, setShowAssign] = useState(false);
  const [confirmDel, setConfirmDel] = useState(false);
  const [cascadeDel, setCascadeDel] = useState(false);

  const dom = LIFE_DOMAIN_MAP[goal.life_domain] ?? LIFE_DOMAIN_MAP.self_growth;
  const nat = GOAL_NATURE_MAP[goal.goal_nature] ?? GOAL_NATURE_MAP.milestone;
  const st = GOAL_STATUS_BADGE[goal.status] ?? GOAL_STATUS_BADGE.active;
  const doneChildren = children.filter((c) => c.status === "completed").length;
  const canAssignToParent = children.length === 0 && availableParents.some((p) => p.id !== goal.id);
  const showQuickExplore =
    children.length === 0 && goal.goal_nature === "exploration" && goal.status !== "completed";
  const hs = goal.linked_habit_summary;

  const openMenu = (e: React.MouseEvent<HTMLButtonElement>) => {
    e.stopPropagation();
    const rect = e.currentTarget.getBoundingClientRect();
    setMenuPos({ x: rect.right - 186, y: rect.bottom + 6 });
  };

  return (
    <>
      <div className="group/goal-card rounded-2xl border border-dashed border-[#DFD4C4]/95 dark:border-[#3A342E]/95 bg-[#FFFDF9]/90 dark:bg-[#211E1B]/90 p-4 shadow-[0_2px_10px_rgba(44,38,33,0.04)] hover:border-[#D97757]/50 dark:hover:border-[#E88D6D]/45 transition-colors">
        <div className="space-y-3 text-xs">
          <div
            onClick={() => (children.length > 0 ? setExpanded((p) => !p) : onEdit(goal))}
            className="flex items-start justify-between gap-3 cursor-pointer"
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
                    className="font-extrabold text-sm text-[var(--wasat-text)] hover:text-[#D97757] dark:hover:text-[#E88D6D] text-left transition-colors"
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

            <div className="flex items-center gap-1.5 shrink-0" onClick={(e) => e.stopPropagation()}>
              {showQuickExplore && (
                <button
                  type="button"
                  disabled={busyKey === `inc-${goal.id}`}
                  onClick={() => onIncrementProgress(goal)}
                  className="px-2.5 py-1 rounded-xl bg-[#D4954A]/15 hover:bg-[#D4954A]/25 text-[#A46B22] dark:text-[#E5AD61] font-bold text-[11px] transition-colors"
                >
                  +1 體驗 ({goal.progress_current}/{goal.progress_target})
                </button>
              )}

              <button
                type="button"
                onClick={openMenu}
                title="目標選項"
                aria-label={`開啟「${goal.title}」選單`}
                className="p-1.5 rounded-lg text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] hover:bg-[#F3ECE1] dark:hover:bg-[#332D28] transition-colors"
              >
                <MoreVertical className="w-4 h-4" />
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
                  onDelete={onDelete}
                />
              ))}
            </div>
          )}
        </div>
      </div>

      {menuPos && (
        <GoalItemMenu
          x={menuPos.x}
          y={menuPos.y}
          isLinkedSchedule={Boolean(goal.linked_schedule_id)}
          isLinkedHabit={Boolean(goal.linked_habit_id)}
          hasAdjustmentLog={goal.adjustment_log.length > 0}
          canAssignParent={canAssignToParent}
          onAddChild={() => onAddChild(goal)}
          onEdit={() => onEdit(goal)}
          onLinkSchedule={() => onLinkSchedule(goal)}
          onOpenLinkHabit={() => onOpenLinkHabit(goal)}
          onToggleAssignParent={() => setShowAssign((p) => !p)}
          onToggleLog={() => setShowLog((p) => !p)}
          onRequestDelete={() => {
            setConfirmDel(true);
            setCascadeDel(false);
          }}
          onClose={() => setMenuPos(null)}
        />
      )}
    </>
  );
};
