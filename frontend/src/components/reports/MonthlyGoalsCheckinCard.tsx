import React, { useCallback, useEffect, useState } from "react";
import { Plus, Target } from "lucide-react";
import {
  annualReviewApi,
  type GoalMissReason,
  type GoalStatus,
  type ReviewGoalCreate,
  type ReviewGoalResponse,
  type ReviewGoalUpdate,
} from "@/api/annualReview";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";
import { GoalFormModal } from "@/components/reports/GoalFormModal";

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
      setGoals(await annualReviewApi.listGoals(year));
    } catch {
      if (fallbackGoals.length > 0) setGoals(fallbackGoals);
    }
  }, [year, fallbackGoals]);

  useEffect(() => {
    void loadGoals();
  }, [loadGoals, month]);

  const handleQuickPatch = async (goalId: number, patch: ReviewGoalUpdate) => {
    const updated = await annualReviewApi.updateGoal(goalId, patch);
    setGoals((prev) => prev.map((g) => (g.id === goalId ? updated : g)));
  };

  const handleCreate = async (payload: ReviewGoalCreate) => {
    await annualReviewApi.createGoal(payload);
    await loadGoals();
  };

  const handleUpdate = async (goalId: number, payload: ReviewGoalUpdate) => {
    await annualReviewApi.updateGoal(goalId, payload);
    await loadGoals();
  };

  const handleDelete = async (goalId: number) => {
    await annualReviewApi.deleteGoal(goalId);
    await loadGoals();
  };

  return (
    <WarmInteractiveCard glowTone="sage" padding="md">
      <div className="space-y-3 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="flex items-center gap-2 font-extrabold text-sm text-[var(--wasat-text)]">
              <Target className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" />
              <span>① 回顧：{year} 年度目標進度檢視</span>
            </div>
            <p className="text-[11px] text-[var(--wasat-text-muted)] mt-0.5">
              即時微調狀態與歸因（修正系統，不責怪意志力）；點擊目標名稱可編輯詳情或連動排程／習慣。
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

        {goals.length === 0 ? (
          <div className="p-4 rounded-2xl border border-dashed border-[var(--wasat-border)] text-center text-[var(--wasat-text-muted)]">
            尚未建立 {year} 年度目標；隨時可在此新增，或於年度回顧頁統一規劃。
          </div>
        ) : (
          <div className="space-y-2">
            {goals.map((g) => (
              <div
                key={g.id}
                className="p-3 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/30 space-y-2"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setEditingGoal(g);
                      setModalOpen(true);
                    }}
                    className="font-extrabold text-[var(--wasat-text)] hover:text-[#D97757] dark:hover:text-[#E88D6D] text-left"
                  >
                    {g.title}
                  </button>
                  <WarmSelect
                    value={g.status}
                    options={STATUS_OPTIONS}
                    onChange={(val) =>
                      void handleQuickPatch(g.id, { status: val as GoalStatus })
                    }
                    className="w-28"
                  />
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
                          onClick={() =>
                            void handleQuickPatch(g.id, {
                              miss_reason: selected ? null : r.value,
                            })
                          }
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
          onClose={() => setModalOpen(false)}
          onSaveCreate={handleCreate}
          onSaveUpdate={handleUpdate}
          onDelete={handleDelete}
        />
      )}
    </WarmInteractiveCard>
  );
};
