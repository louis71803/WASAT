import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Plus, Target } from "lucide-react";
import {
  annualReviewApi,
  type GoalBatchTreeCreate,
  type GoalMissReason,
  type GoalStatus,
  type ReviewGoalCreate,
  type ReviewGoalResponse,
  type ReviewGoalUpdate,
} from "@/api/annualReview";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";
import {
  GOAL_NATURE_MAP,
  LIFE_DOMAIN_MAP,
  nestFlatGoals,
} from "@/components/goals/goalConstants";
import { GoalFormModal } from "@/components/reports/GoalFormModal";
import { useAvatarStore } from "@/stores/useAvatarStore";

const STATUS_OPTIONS: WarmSelectOption[] = [
  { value: "active", label: "進行中" },
  { value: "completed", label: "已完成" },
  { value: "adjusted", label: "調整方向" },
  { value: "dropped", label: "暫停 / 放下" },
];

const MISS_REASONS: ReadonlyArray<{ value: GoalMissReason; label: string }> = [
  { value: "optimistic", label: "預估太樂觀" },
  { value: "priority", label: "優先級錯置" },
  { value: "external", label: "外部變動" },
  { value: "adjusted", label: "調整方向" },
];

interface MonthlyGoalsCheckinCardProps {
  year: number;
  month: string;
  fallbackGoals?: ReviewGoalResponse[];
}

export const MonthlyGoalsCheckinCard: React.FC<MonthlyGoalsCheckinCardProps> = ({
  year,
  month,
  fallbackGoals = [],
}) => {
  const [goals, setGoals] = useState<ReviewGoalResponse[]>(fallbackGoals);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingGoal, setEditingGoal] = useState<ReviewGoalResponse | null>(null);

  const loadGoals = useCallback(async () => {
    try {
      setGoals(await annualReviewApi.listGoals({ year, includeHabitProgress: true }));
    } catch {
      if (fallbackGoals.length > 0) setGoals(fallbackGoals);
    }
  }, [year, fallbackGoals]);

  useEffect(() => {
    void loadGoals();
  }, [loadGoals, month]);

  const treeRoots = useMemo(() => nestFlatGoals(goals), [goals]);
  const parentOptions = useMemo(() => goals.filter((g) => g.parent_goal_id === null), [goals]);

  const handleQuickPatch = async (goal: ReviewGoalResponse, patch: ReviewGoalUpdate) => {
    const updated = await annualReviewApi.updateGoal(goal.id, patch);
    if (goal.status !== "completed" && patch.status === "completed") {
      useAvatarStore.getState().triggerLifeEvent("goal", { title: goal.title });
    }
    setGoals((prev) => prev.map((g) => (g.id === goal.id ? { ...updated, linked_habit_summary: g.linked_habit_summary } : g)));
  };

  const handleCreate = async (payload: ReviewGoalCreate) => {
    await annualReviewApi.createGoal(payload);
    await loadGoals();
  };

  const handleCreateTree = async (payload: GoalBatchTreeCreate) => {
    await annualReviewApi.createGoalTree(payload);
    await loadGoals();
  };

  const handleUpdate = async (goalId: number, payload: ReviewGoalUpdate) => {
    await annualReviewApi.updateGoal(goalId, payload);
    await loadGoals();
  };

  const handleDelete = async (goalId: number, cascadeChildren = false) => {
    await annualReviewApi.deleteGoal(goalId, cascadeChildren);
    await loadGoals();
  };

  const renderGoalRow = (g: ReviewGoalResponse, isChild: boolean) => {
    const dom = LIFE_DOMAIN_MAP[g.life_domain] ?? LIFE_DOMAIN_MAP.self_growth;
    const nat = GOAL_NATURE_MAP[g.goal_nature] ?? GOAL_NATURE_MAP.milestone;
    const showInc = (g.goal_nature === "exploration" || g.progress_target > 1) && g.status !== "completed";
    return (
      <div
        key={g.id}
        className={`p-3 rounded-2xl border border-[var(--wasat-border)] space-y-2 ${
          isChild ? "ml-5 bg-[var(--wasat-surface)]" : "bg-[var(--wasat-surface-muted)]/30"
        }`}
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5 min-w-0">
            <button
              type="button"
              onClick={() => {
                setEditingGoal(g);
                setModalOpen(true);
              }}
              className="font-extrabold text-[var(--wasat-text)] hover:text-[#D97757] dark:hover:text-[#E88D6D] text-left"
            >
              {isChild ? `↳ ${g.title}` : g.title}
            </button>
            {!isChild && (
              <span className={`px-1.5 py-0.5 rounded-md text-[10px] font-bold ${dom.badgeCls}`}>
                {dom.icon} {dom.label}
              </span>
            )}
            <span className={`px-1.5 py-0.5 rounded-md text-[10px] font-bold ${nat.badgeCls}`}>
              {nat.icon} {nat.shortLabel}
            </span>
            {g.progress_target > 1 && (
              <span className="text-[10px] font-mono text-[var(--wasat-text-muted)]">
                {g.progress_current}/{g.progress_target}
              </span>
            )}
            {g.linked_habit_summary && (
              <span className="text-[10px] font-mono text-[#4F8A6E] dark:text-[#6EB08F] font-semibold">
                🔥 {g.linked_habit_summary.current_streak}連勝
                {g.linked_habit_summary.total_target
                  ? ` · ${g.linked_habit_summary.total_progress}/${g.linked_habit_summary.total_target}${g.linked_habit_summary.unit}`
                  : ""}
              </span>
            )}
          </div>

          <div className="flex items-center gap-1.5">
            {showInc && (
              <button
                type="button"
                onClick={() => {
                  const next = g.progress_current + 1;
                  void handleQuickPatch(g, {
                    progress_current: next,
                    ...(next >= g.progress_target ? { status: "completed" } : {}),
                  });
                }}
                className="px-2 py-1 rounded-lg bg-[#D4954A]/15 text-[#A46B22] dark:text-[#E5AD61] text-[10px] font-bold"
              >
                +1
              </button>
            )}
            <WarmSelect
              value={g.status}
              options={STATUS_OPTIONS}
              onChange={(val) => void handleQuickPatch(g, { status: val as GoalStatus })}
              className="w-28"
            />
          </div>
        </div>

        {g.status !== "completed" && (
          <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
            <span className="text-[var(--wasat-text-muted)]">輕量歸因：</span>
            {MISS_REASONS.map((r) => {
              const selected = g.miss_reason === r.value;
              return (
                <button
                  key={r.value}
                  type="button"
                  onClick={() => void handleQuickPatch(g, { miss_reason: selected ? null : r.value })}
                  className={`px-2 py-0.5 rounded-full border transition font-semibold ${
                    selected
                      ? "border-[#D97757] bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D]"
                      : "border-[var(--wasat-border)] bg-[var(--wasat-surface)] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
                  }`}
                >
                  {r.label}
                </button>
              );
            })}
          </div>
        )}
      </div>
    );
  };

  return (
    <WarmInteractiveCard glowTone="sage" padding="md">
      <div className="space-y-3 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="flex items-center gap-2 font-extrabold text-sm text-[var(--wasat-text)]">
              <Target className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" />
              <span>① 回顧：{year} 年度母子目標進度檢視</span>
            </div>
            <p className="text-[11px] text-[var(--wasat-text-muted)] mt-0.5">
              即時微調進度、狀態與系統歸因；與習慣頁「目標追蹤」及年度回顧即時同步。
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              setEditingGoal(null);
              setModalOpen(true);
            }}
            className="flex items-center gap-1 px-3 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:border-[#D97757] font-bold text-[var(--wasat-text)]"
          >
            <Plus className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
            <span>新增年度目標</span>
          </button>
        </div>

        {treeRoots.length === 0 ? (
          <div className="p-4 rounded-2xl border border-dashed border-[var(--wasat-border)] text-center text-[var(--wasat-text-muted)]">
            尚未建立 {year} 年度目標；隨時可在此新增，或於習慣頁「目標追蹤」統一管理。
          </div>
        ) : (
          <div className="space-y-2">
            {treeRoots.map((root) => (
              <div key={root.id} className="space-y-1.5">
                {renderGoalRow(root, false)}
                {(root.children ?? []).map((child) => renderGoalRow(child, true))}
              </div>
            ))}
          </div>
        )}
      </div>

      {modalOpen && (
        <GoalFormModal
          key={editingGoal?.id ?? "new-monthly-goal"}
          open={modalOpen}
          targetYear={year}
          initial={editingGoal}
          parentOptions={parentOptions}
          onClose={() => setModalOpen(false)}
          onSaveCreate={handleCreate}
          onSaveTree={handleCreateTree}
          onSaveUpdate={handleUpdate}
          onDelete={handleDelete}
        />
      )}
    </WarmInteractiveCard>
  );
};
