import React, { useCallback, useEffect, useMemo, useState } from "react";
import { BookOpenCheck, Plus, Sparkles } from "lucide-react";
import {
  annualReviewApi,
  type GoalBatchTreeCreate,
  type GoalReflectionAnchorOut,
  type ReviewGoalCreate,
  type ReviewGoalResponse,
  type ReviewGoalUpdate,
} from "@/api/annualReview";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";
import { GoalLinkHabitPopover } from "@/components/goals/GoalLinkHabitPopover";
import { GoalTreeList } from "@/components/goals/GoalTreeList";
import { GoalFormModal } from "@/components/reports/GoalFormModal";
import { useAvatarStore } from "@/stores/useAvatarStore";

export const GoalTrackingTab: React.FC = () => {
  const nowYear = new Date().getFullYear();
  const [targetYear, setTargetYear] = useState<number>(nowYear);
  const [goalsTree, setGoalsTree] = useState<ReviewGoalResponse[]>([]);
  const [anchor, setAnchor] = useState<GoalReflectionAnchorOut | null>(null);
  const [showAnchor, setShowAnchor] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingGoal, setEditingGoal] = useState<ReviewGoalResponse | null>(null);
  const [presetParentId, setPresetParentId] = useState<number | null>(null);
  const [linkHabitGoal, setLinkHabitGoal] = useState<ReviewGoalResponse | null>(null);
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      const [tree, anc] = await Promise.all([
        annualReviewApi.listGoals({ year: targetYear, asTree: true, includeHabitProgress: true }),
        annualReviewApi.getReflectionAnchor(targetYear).catch(() => null),
      ]);
      setGoalsTree(tree);
      setAnchor(anc);
    } catch {
      // Graceful fallback
    }
  }, [targetYear]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  useEffect(() => {
    const onVisible = () => {
      if (document.visibilityState === "visible") void loadData();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => document.removeEventListener("visibilitychange", onVisible);
  }, [loadData]);

  const flatGoals = useMemo(() => {
    const list: ReviewGoalResponse[] = [];
    for (const r of goalsTree) {
      list.push(r);
      for (const c of r.children ?? []) list.push(c);
    }
    return list;
  }, [goalsTree]);

  const parentOptions = useMemo(
    () => goalsTree.filter((g) => g.parent_goal_id === null),
    [goalsTree]
  );

  const kpis = useMemo(() => {
    const parents = goalsTree.length;
    const total = flatGoals.length;
    const completed = flatGoals.filter((g) => g.status === "completed").length;
    const linkedHabits = flatGoals.filter((g) => g.linked_habit_id !== null).length;
    return { parents, total, completed, linkedHabits };
  }, [goalsTree, flatGoals]);

  const yearOptions: WarmSelectOption[] = useMemo(
    () => [nowYear + 1, nowYear, nowYear - 1].map((y) => ({ value: String(y), label: `${y} 年度目標` })),
    [nowYear]
  );

  const handleToggleComplete = async (goal: ReviewGoalResponse) => {
    const nextStatus = goal.status === "completed" ? "active" : "completed";
    setBusyKey(`toggle-${goal.id}`);
    try {
      await annualReviewApi.updateGoal(goal.id, {
        status: nextStatus,
        progress_current: nextStatus === "completed" ? goal.progress_target : goal.progress_current,
      });
      if (nextStatus === "completed") {
        useAvatarStore.getState().triggerLifeEvent("goal", { title: goal.title });
      }
      await loadData();
    } finally {
      setBusyKey(null);
    }
  };

  const handleIncrementProgress = async (goal: ReviewGoalResponse) => {
    const next = goal.progress_current + 1;
    const justDone = next >= goal.progress_target && goal.status !== "completed";
    setBusyKey(`inc-${goal.id}`);
    try {
      await annualReviewApi.updateGoal(goal.id, {
        progress_current: next,
        ...(justDone ? { status: "completed" } : {}),
      });
      if (justDone) {
        useAvatarStore.getState().triggerLifeEvent("goal", { title: goal.title });
        setNotice(`🎉 達成目標「${goal.title}」！`);
      }
      await loadData();
    } finally {
      setBusyKey(null);
    }
  };

  const handleAssignParent = async (goalId: number, parentId: number | null) => {
    setBusyKey(`assign-${goalId}`);
    try {
      await annualReviewApi.updateGoal(goalId, { parent_goal_id: parentId });
      setNotice(parentId ? "已將目標歸屬至母目標底下。" : "已移出為獨立目標。");
      await loadData();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "歸屬失敗");
    } finally {
      setBusyKey(null);
    }
  };

  const handleLinkSchedule = async (goal: ReviewGoalResponse) => {
    setBusyKey(`sched-${goal.id}`);
    try {
      await annualReviewApi.linkGoalToSchedule(goal.id, {});
      setNotice(`已為「${goal.title}」排入行事曆回看提醒。`);
      await loadData();
    } finally {
      setBusyKey(null);
    }
  };

  const handleDelete = async (goalId: number, cascadeChildren: boolean) => {
    await annualReviewApi.deleteGoal(goalId, cascadeChildren);
    setNotice(cascadeChildren ? "已一併刪除母目標與底下子行動。" : "已刪除目標（子行動已保留為獨立目標）。");
    await loadData();
  };

  const handleCreate = async (payload: ReviewGoalCreate) => {
    await annualReviewApi.createGoal(payload);
    setNotice(`已建立 ${payload.target_year} 目標「${payload.title}」。`);
    await loadData();
  };

  const handleCreateTree = async (payload: GoalBatchTreeCreate) => {
    await annualReviewApi.createGoalTree(payload);
    setNotice(`已原子建立母目標「${payload.title}」及 ${payload.children.length} 項子行動！`);
    await loadData();
  };

  const handleUpdate = async (goalId: number, payload: ReviewGoalUpdate) => {
    const prev = flatGoals.find((g) => g.id === goalId);
    await annualReviewApi.updateGoal(goalId, payload);
    if (prev && prev.status !== "completed" && payload.status === "completed") {
      useAvatarStore.getState().triggerLifeEvent("goal", { title: payload.title ?? prev.title });
    }
    await loadData();
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <WarmSelect
            value={String(targetYear)}
            options={yearOptions}
            onChange={(v) => setTargetYear(Number(v))}
            className="w-40"
          />
          {anchor && (
            <button
              type="button"
              onClick={() => setShowAnchor((p) => !p)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:border-[#D97757] text-xs font-bold text-[var(--wasat-text)]"
            >
              <BookOpenCheck className="w-3.5 h-3.5 text-[#4F8A6E] dark:text-[#6EB08F]" />
              <span>
                {anchor.has_reflection_data
                  ? `慢想錨點（${anchor.source_review_year} 年 · ${anchor.answers_count} 題）`
                  : "慢想錨點（尚未填寫）"}
              </span>
            </button>
          )}
        </div>

        <button
          type="button"
          onClick={() => {
            setEditingGoal(null);
            setPresetParentId(null);
            setModalOpen(true);
          }}
          className="flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white text-xs font-bold shadow-sm"
        >
          <Plus className="w-4 h-4" />
          <span>新增年度目標</span>
        </button>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <WarmInteractiveCard glowTone="terracotta" padding="sm">
          <span className="text-[11px] text-[var(--wasat-text-muted)] block">頂層母目標</span>
          <span className="text-xl font-extrabold font-mono">{kpis.parents}</span>
        </WarmInteractiveCard>
        <WarmInteractiveCard glowTone="neutral" padding="sm">
          <span className="text-[11px] text-[var(--wasat-text-muted)] block">總目標 / 行動</span>
          <span className="text-xl font-extrabold font-mono">{kpis.total}</span>
        </WarmInteractiveCard>
        <WarmInteractiveCard glowTone="sage" padding="sm">
          <span className="text-[11px] text-[var(--wasat-text-muted)] block">已完成</span>
          <span className="text-xl font-extrabold font-mono text-[#4F8A6E] dark:text-[#6EB08F]">{kpis.completed}</span>
        </WarmInteractiveCard>
        <WarmInteractiveCard glowTone="amber" padding="sm">
          <span className="text-[11px] text-[var(--wasat-text-muted)] block">已連動習慣</span>
          <span className="text-xl font-extrabold font-mono text-[#D4954A] dark:text-[#E5AD61]">{kpis.linkedHabits}</span>
        </WarmInteractiveCard>
      </div>

      {showAnchor && anchor && (
        <WarmInteractiveCard glowTone="amber" padding="md">
          <div className="space-y-1.5 text-xs">
            <div className="flex items-center gap-1.5 font-extrabold text-[var(--wasat-text)]">
              <Sparkles className="w-4 h-4 text-[#D97757]" />
              <span>慢想自省與年度總結信錨點（AI 調整目標前必讀）</span>
            </div>
            <pre className="whitespace-pre-wrap font-sans text-[11px] leading-relaxed text-[var(--wasat-text-muted)] max-h-60 overflow-y-auto">
              {anchor.summary_markdown}
            </pre>
          </div>
        </WarmInteractiveCard>
      )}

      {notice && (
        <div className="p-2.5 rounded-xl bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D] text-xs font-semibold">
          {notice}
        </div>
      )}

      <GoalTreeList
        goals={goalsTree}
        alreadyNested
        emptyMessage={`${targetYear} 年尚無母目標；點右上角「新增年度目標」，用 1 個母目標搭配 1–3 個子行動輕鬆追蹤！`}
        busyKey={busyKey}
        onEdit={(g) => {
          setEditingGoal(g);
          setPresetParentId(g.parent_goal_id);
          setModalOpen(true);
        }}
        onAddChild={(parent) => {
          setEditingGoal(null);
          setPresetParentId(parent.id);
          setModalOpen(true);
        }}
        onToggleComplete={(g) => void handleToggleComplete(g)}
        onIncrementProgress={(g) => void handleIncrementProgress(g)}
        onAssignParent={(id, pid) => void handleAssignParent(id, pid)}
        onLinkSchedule={(g) => void handleLinkSchedule(g)}
        onOpenLinkHabit={(g) => setLinkHabitGoal(g)}
        onDelete={(id, cascade) => void handleDelete(id, cascade)}
      />

      {modalOpen && (
        <GoalFormModal
          key={`${editingGoal?.id ?? "new"}-${presetParentId ?? "root"}`}
          open={modalOpen}
          targetYear={targetYear}
          initial={editingGoal}
          presetParentId={presetParentId}
          parentOptions={parentOptions}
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
        onLinked={() => void loadData()}
      />
    </div>
  );
};
