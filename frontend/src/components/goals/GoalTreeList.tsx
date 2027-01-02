import React, { useMemo, useState } from "react";
import { ChevronDown, ChevronRight, Sparkles } from "lucide-react";
import type { GoalNature, LifeDomain, ReviewGoalResponse } from "@/api/goalsTypes";
import { GoalTreeCard } from "@/components/goals/GoalTreeCard";
import {
  GOAL_NATURE_LIST,
  LIFE_DOMAIN_LIST,
  nestFlatGoals,
} from "@/components/goals/goalConstants";

interface GoalTreeListProps {
  goals: ReviewGoalResponse[];
  alreadyNested?: boolean;
  embedded?: boolean;
  emptyMessage?: string;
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

export const GoalTreeList: React.FC<GoalTreeListProps> = ({
  goals,
  alreadyNested = false,
  embedded = false,
  emptyMessage = "尚未設定目標，寫下 1–3 個聚焦的年度母目標就很棒了。",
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
  const [domainFilter, setDomainFilter] = useState<LifeDomain | "all">("all");
  const [natureFilter, setNatureFilter] = useState<GoalNature | "all">("all");
  const [showStandalone, setShowStandalone] = useState(true);

  const treeRoots = useMemo(
    () => (alreadyNested ? goals : nestFlatGoals(goals)),
    [goals, alreadyNested]
  );

  const filteredRoots = useMemo<ReviewGoalResponse[]>(() => {
    const out: ReviewGoalResponse[] = [];
    for (const root of treeRoots) {
      const domainOk = domainFilter === "all" || root.life_domain === domainFilter;
      const rootNatureOk = natureFilter === "all" || root.goal_nature === natureFilter;
      const matchingChildren = (root.children ?? []).filter(
        (c) =>
          (domainFilter === "all" || c.life_domain === domainFilter) &&
          (natureFilter === "all" || c.goal_nature === natureFilter)
      );
      if (domainOk && rootNatureOk) {
        out.push({ ...root, children: natureFilter === "all" ? (root.children ?? []) : matchingChildren });
      } else if (matchingChildren.length > 0) {
        out.push({ ...root, children: matchingChildren });
      }
    }
    return out;
  }, [treeRoots, domainFilter, natureFilter]);

  const { northStars, standaloneItems } = useMemo(() => {
    const parents: ReviewGoalResponse[] = [];
    const singles: ReviewGoalResponse[] = [];
    for (const root of filteredRoots) {
      if ((root.children?.length ?? 0) > 0 || root.goal_type === "annual_goal") {
        parents.push(root);
      } else {
        singles.push(root);
      }
    }
    return { northStars: parents, standaloneItems: singles };
  }, [filteredRoots]);

  const availableParents = useMemo(
    () => treeRoots.filter((r) => r.parent_goal_id === null),
    [treeRoots]
  );

  return (
    <div className="space-y-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => setDomainFilter("all")}
            className={`px-2.5 py-1 rounded-xl font-bold transition ${
              domainFilter === "all"
                ? "bg-[#2C2621] text-[#FFFDF9] dark:bg-[#F2ECE4] dark:text-[#211E1B]"
                : "bg-[var(--wasat-surface-muted)] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
            }`}
          >
            全部領域
          </button>
          {LIFE_DOMAIN_LIST.map((d) => (
            <button
              key={d.value}
              type="button"
              onClick={() => setDomainFilter(d.value)}
              className={`px-2.5 py-1 rounded-xl font-bold transition ${
                domainFilter === d.value
                  ? "bg-[#D97757] text-white shadow-sm"
                  : "bg-[var(--wasat-surface-muted)] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
              }`}
            >
              {d.icon} {d.label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => setNatureFilter("all")}
            className={`px-2 py-1 rounded-lg font-bold transition ${
              natureFilter === "all"
                ? "bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D]"
                : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
            }`}
          >
            全性質
          </button>
          {GOAL_NATURE_LIST.map((n) => (
            <button
              key={n.value}
              type="button"
              onClick={() => setNatureFilter(n.value)}
              className={`px-2 py-1 rounded-lg font-bold transition ${
                natureFilter === n.value
                  ? "bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D]"
                  : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
              }`}
            >
              {n.icon} {n.shortLabel}
            </button>
          ))}
        </div>
      </div>

      {filteredRoots.length === 0 ? (
        <div className="p-6 rounded-2xl border border-dashed border-[var(--wasat-border)] text-center space-y-2 text-xs text-[var(--wasat-text-muted)]">
          <Sparkles className="w-6 h-6 text-[#D97757] dark:text-[#E88D6D] mx-auto" />
          <p>{emptyMessage}</p>
        </div>
      ) : (
        <div className="space-y-3">
          {northStars.map((root, idx) => (
            <GoalTreeCard
              key={root.id}
              goal={root}
              availableParents={availableParents}
              defaultExpanded={idx < 2 && (root.children?.length ?? 0) > 0}
              embedded={embedded}
              busyKey={busyKey}
              onEdit={onEdit}
              onAddChild={onAddChild}
              onToggleComplete={onToggleComplete}
              onIncrementProgress={onIncrementProgress}
              onAssignParent={onAssignParent}
              onLinkSchedule={onLinkSchedule}
              onOpenLinkHabit={onOpenLinkHabit}
              onDelete={onDelete}
            />
          ))}

          {standaloneItems.length > 0 && (
            <div className="space-y-2 pt-1">
              <button
                type="button"
                onClick={() => setShowStandalone((p) => !p)}
                className="flex items-center gap-1.5 text-xs font-extrabold text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
              >
                {showStandalone ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
                <span>未歸類獨立目標 / 小實驗 ({standaloneItems.length}) — 點「歸屬」可快速收斂至母目標</span>
              </button>
              {showStandalone && (
                <div className="space-y-2">
                  {standaloneItems.map((item) => (
                    <GoalTreeCard
                      key={item.id}
                      goal={item}
                      availableParents={availableParents}
                      embedded={embedded}
                      busyKey={busyKey}
                      onEdit={onEdit}
                      onAddChild={onAddChild}
                      onToggleComplete={onToggleComplete}
                      onIncrementProgress={onIncrementProgress}
                      onAssignParent={onAssignParent}
                      onLinkSchedule={onLinkSchedule}
                      onOpenLinkHabit={onOpenLinkHabit}
                      onDelete={onDelete}
                    />
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
