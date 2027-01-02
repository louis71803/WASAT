import React, { useMemo, useState } from "react";
import { ArrowUpRight, Plus, Sparkles, Target } from "lucide-react";
import {
  annualReviewApi,
  type GoalBatchTreeCreate,
  type ReviewGoalCreate,
  type ReviewGoalResponse,
  type ReviewGoalUpdate,
} from "@/api/annualReview";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { GoalLinkHabitPopover } from "@/components/goals/GoalLinkHabitPopover";
import { GoalTreeList } from "@/components/goals/GoalTreeList";
import { GoalFormModal } from "@/components/reports/GoalFormModal";
import { useAvatarStore } from "@/stores/useAvatarStore";

interface AnnualGoalsSectionProps {
  reviewYear: number;
  goalsCurrentYear: ReviewGoalResponse[];
  goalsNextYear: ReviewGoalResponse[];
  suggestedNextGoals: string[];
  selectedPersonaId?: number | null;
  onGoalUpserted: (goal: ReviewGoalResponse) => void;
  onGoalRemoved: (goalId: number) => void;
  onGoalsReloaded?: (year: number, list: ReviewGoalResponse[]) => void;
  onOpenGoalsDashboard?: () => void;
}

export const AnnualGoalsSection: React.FC<AnnualGoalsSectionProps> = ({
  reviewYear,
  goalsCurrentYear,
  goalsNextYear,
  suggestedNextGoals,
  selectedPersonaId = null,
  onGoalUpserted,
  onGoalRemoved,
  onGoalsReloaded,
  onOpenGoalsDashboard,
}) => {
  const [viewYear, setViewYear] = useState<"next" | "current">("next");
  const [modalOpen, setModalOpen] = useState(false);
  const [editingGoal, setEditingGoal] = useState<ReviewGoalResponse | null>(null);
  const [presetParentId, setPresetParentId] = useState<number | null>(null);
  const [prefillTitle, setPrefillTitle] = useState("");
  const [linkHabitGoal, setLinkHabitGoal] = useState<ReviewGoalResponse | null>(null);
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const activeYear = viewYear === "next" ? reviewYear + 1 : reviewYear;
  const activeGoals = viewYear === "next" ? goalsNextYear : goalsCurrentYear;
  const parentOptions = useMemo(
    () => activeGoals.filter((g) => g.parent_goal_id === null),
    [activeGoals]
  );

  const reloadYear = async () => {
    const list = await annualReviewApi.listGoals({ year: activeYear, includeHabitProgress: true });
    if (onGoalsReloaded) onGoalsReloaded(activeYear, list);
    else list.forEach(onGoalUpserted);
  };

  const openNewGoal = (suggested = "", parentId: number | null = null) => {
    setEditingGoal(null);
    setPresetParentId(parentId);
    setPrefillTitle(suggested);
    setModalOpen(true);
  };

  const handleCreate = async (payload: ReviewGoalCreate) => {
    const created = await annualReviewApi.createGoal(payload);
    onGoalUpserted(created);
    setNotice(`已建立 ${payload.target_year} 目標「${payload.title}」。`);
  };

  const handleCreateTree = async (payload: GoalBatchTreeCreate) => {
    await annualReviewApi.createGoalTree(payload);
    await reloadYear();
    setNotice(`已原子建立母目標「${payload.title}」及 ${payload.children.length} 項子行動！`);
  };

  const handleUpdate = async (goalId: number, payload: ReviewGoalUpdate) => {
    const prev = activeGoals.find((g) => g.id === goalId);
    const updated = await annualReviewApi.updateGoal(goalId, payload);
    onGoalUpserted(updated);
    if (prev && prev.status !== "completed" && payload.status === "completed") {
      useAvatarStore.getState().triggerLifeEvent("goal", { title: updated.title });
    }
    setNotice("已更新目標內容。");
  };

  const handleDelete = async (goalId: number, cascadeChildren = false) => {
    const childIds = activeGoals.filter((g) => g.parent_goal_id === goalId).map((g) => g.id);
    await annualReviewApi.deleteGoal(goalId, cascadeChildren);
    onGoalRemoved(goalId);
    if (cascadeChildren) {
      childIds.forEach((cid) => onGoalRemoved(cid));
    }
    await reloadYear();
    setNotice(cascadeChildren ? "已一併刪除母目標與子行動。" : "已刪除目標。");
  };

  const handleToggleComplete = async (goal: ReviewGoalResponse) => {
    const nextStatus = goal.status === "completed" ? "active" : "completed";
    await handleUpdate(goal.id, {
      status: nextStatus,
      progress_current: nextStatus === "completed" ? goal.progress_target : goal.progress_current,
    });
  };

  const handleIncrementProgress = async (goal: ReviewGoalResponse) => {
    const next = goal.progress_current + 1;
    const done = next >= goal.progress_target && goal.status !== "completed";
    setBusyKey(`inc-${goal.id}`);
    try {
      await handleUpdate(goal.id, { progress_current: next, ...(done ? { status: "completed" } : {}) });
    } finally {
      setBusyKey(null);
    }
  };

  const handleLinkSchedule = async (goal: ReviewGoalResponse) => {
    setBusyKey(`sched-${goal.id}`);
    try {
      const updated = await annualReviewApi.linkGoalToSchedule(goal.id, {});
      onGoalUpserted(updated);
      setNotice(`已將「${goal.title}」回看提醒排入行事曆！`);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "排入行事曆失敗");
    } finally {
      setBusyKey(null);
    }
  };

  return (
    <WarmInteractiveCard glowTone="sage" padding="md">
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 font-extrabold text-sm text-[var(--wasat-text)]">
              <Target className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" />
              <span>第三層：跨年母子目標閉環（年／月／習慣頁共用）</span>
            </div>
            <p className="text-[11px] text-[var(--wasat-text-muted)] mt-0.5">
              以母目標收斂子行動，不製造平級壓迫感；平日可直接於習慣頁「目標追蹤」追蹤進度。
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <div className="flex items-center gap-0.5 p-0.5 rounded-xl bg-[var(--wasat-surface-muted)] border border-[var(--wasat-border)] font-bold">
              <button
                type="button"
                onClick={() => setViewYear("next")}
                className={`px-2.5 py-1 rounded-lg transition ${
                  viewYear === "next"
                    ? "bg-[var(--wasat-surface)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                    : "text-[var(--wasat-text-muted)]"
                }`}
              >
                {reviewYear + 1} 明年 ({goalsNextYear.length})
              </button>
              <button
                type="button"
                onClick={() => setViewYear("current")}
                className={`px-2.5 py-1 rounded-lg transition ${
                  viewYear === "current"
                    ? "bg-[var(--wasat-surface)] text-[#4F8A6E] dark:text-[#6EB08F] shadow-sm"
                    : "text-[var(--wasat-text-muted)]"
                }`}
              >
                {reviewYear} 今年 ({goalsCurrentYear.length})
              </button>
            </div>

            {onOpenGoalsDashboard && (
              <button
                type="button"
                onClick={onOpenGoalsDashboard}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl border border-[#4F8A6E]/40 bg-[#4F8A6E]/10 hover:bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F] font-bold"
              >
                <span>🎯 前往目標追蹤儀表板</span>
                <ArrowUpRight className="w-3.5 h-3.5" />
              </button>
            )}

            <button
              type="button"
              onClick={() => openNewGoal("")}
              className="flex items-center gap-1 px-3 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white font-bold shadow-sm"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>新增目標</span>
            </button>
          </div>
        </div>

        {viewYear === "next" && suggestedNextGoals.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 text-[11px]">
            <span className="flex items-center gap-1 font-bold text-[var(--wasat-text-muted)]">
              <Sparkles className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
              <span>夥伴建議方向（點擊採納）：</span>
            </span>
            {suggestedNextGoals.map((s, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => openNewGoal(s)}
                className="px-2.5 py-1 rounded-full border border-dashed border-[#D97757]/45 bg-[var(--wasat-accent-soft)]/60 text-[#C46344] dark:text-[#E88D6D] hover:bg-[var(--wasat-accent-soft)] font-semibold transition"
              >
                + {s}
              </button>
            ))}
          </div>
        )}

        {notice && (
          <div className="p-2.5 rounded-xl bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D] text-xs font-semibold">
            {notice}
          </div>
        )}

        <GoalTreeList
          goals={activeGoals}
          embedded
          emptyMessage={`${activeYear} 年尚無設定目標。寫下 1–3 個聚焦的年度母目標，底下再掛可控子行動即可。`}
          busyKey={busyKey}
          onEdit={(g) => {
            setEditingGoal(g);
            setPresetParentId(g.parent_goal_id);
            setPrefillTitle("");
            setModalOpen(true);
          }}
          onAddChild={(parent) => openNewGoal("", parent.id)}
          onToggleComplete={(g) => void handleToggleComplete(g)}
          onIncrementProgress={(g) => void handleIncrementProgress(g)}
          onAssignParent={(id, pid) => void handleUpdate(id, { parent_goal_id: pid })}
          onLinkSchedule={(g) => void handleLinkSchedule(g)}
          onOpenLinkHabit={(g) => setLinkHabitGoal(g)}
          onDelete={(id, cascade) => void handleDelete(id, cascade)}
        />
      </div>

      {modalOpen && (
        <GoalFormModal
          key={`${editingGoal?.id ?? "new"}-${presetParentId ?? "root"}-${prefillTitle}`}
          open={modalOpen}
          targetYear={activeYear}
          initial={editingGoal}
          presetParentId={presetParentId}
          parentOptions={parentOptions}
          prefillTitle={prefillTitle}
          personaId={selectedPersonaId}
          onClose={() => setModalOpen(false)}
          onSaveCreate={handleCreate}
          onSaveTree={handleCreateTree}
          onSaveUpdate={handleUpdate}
          onDelete={handleDelete}
        />
      )}

      <GoalLinkHabitPopover
        goal={linkHabitGoal}
        onClose={() => setLinkHabitGoal(null)}
        onLinked={(updated) => {
          onGoalUpserted(updated);
          setNotice(`已為「${updated.title}」連結習慣追蹤！`);
        }}
      />
    </WarmInteractiveCard>
  );
};
