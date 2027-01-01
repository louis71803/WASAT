import React, { useState } from "react";
import { CalendarClock, Check, Flame, Plus, Sparkles, Target } from "lucide-react";
import {
  annualReviewApi,
  type ReviewGoalCreate,
  type ReviewGoalResponse,
  type ReviewGoalUpdate,
} from "@/api/annualReview";
import { ApiError } from "@/api/client";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { GoalFormModal } from "@/components/reports/GoalFormModal";

const TYPE_LABELS: Record<string, string> = {
  annual_goal: "年度目標",
  monthly_experiment: "下月實驗",
  keep_practice: "保留做法",
};

const STATUS_STYLE: Record<string, { label: string; cls: string }> = {
  active: { label: "進行中", cls: "bg-[#D97757]/15 text-[#C46344] dark:text-[#E88D6D]" },
  completed: { label: "已完成", cls: "bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F]" },
  adjusted: { label: "已調整", cls: "bg-amber-500/15 text-amber-800 dark:text-amber-300" },
  dropped: { label: "已放下", cls: "bg-[var(--wasat-surface-muted)] text-[var(--wasat-text-muted)]" },
};

interface AnnualGoalsSectionProps {
  reviewYear: number;
  goalsCurrentYear: ReviewGoalResponse[];
  goalsNextYear: ReviewGoalResponse[];
  suggestedNextGoals: string[];
  selectedPersonaId?: number | null;
  onGoalUpserted: (goal: ReviewGoalResponse) => void;
  onGoalRemoved: (goalId: number) => void;
}

export const AnnualGoalsSection: React.FC<AnnualGoalsSectionProps> = ({
  reviewYear,
  goalsCurrentYear,
  goalsNextYear,
  suggestedNextGoals,
  selectedPersonaId = null,
  onGoalUpserted,
  onGoalRemoved,
}) => {
  const [viewYear, setViewYear] = useState<"next" | "current">("next");
  const [modalOpen, setModalOpen] = useState(false);
  const [editingGoal, setEditingGoal] = useState<ReviewGoalResponse | null>(null);
  const [prefillTitle, setPrefillTitle] = useState("");
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const activeYear = viewYear === "next" ? reviewYear + 1 : reviewYear;
  const activeGoals = viewYear === "next" ? goalsNextYear : goalsCurrentYear;

  const openNewGoal = (suggested = "") => {
    setEditingGoal(null);
    setPrefillTitle(suggested);
    setModalOpen(true);
  };

  const openEditGoal = (goal: ReviewGoalResponse) => {
    setEditingGoal(goal);
    setPrefillTitle("");
    setModalOpen(true);
  };

  const handleCreate = async (payload: ReviewGoalCreate) => {
    const created = await annualReviewApi.createGoal(payload);
    onGoalUpserted(created);
    setNotice(`已建立 ${payload.target_year} 目標「${payload.title}」，月度回顧將自動帶出追蹤！`);
  };

  const handleUpdate = async (goalId: number, payload: ReviewGoalUpdate) => {
    const updated = await annualReviewApi.updateGoal(goalId, payload);
    onGoalUpserted(updated);
    setNotice("已更新目標內容。");
  };

  const handleDelete = async (goalId: number) => {
    await annualReviewApi.deleteGoal(goalId);
    onGoalRemoved(goalId);
    setNotice("已刪除目標。");
  };

  const handleLinkSchedule = async (e: React.MouseEvent, goal: ReviewGoalResponse) => {
    e.stopPropagation();
    setBusyKey(`sched-${goal.id}`);
    setNotice(null);
    try {
      const updated = await annualReviewApi.linkGoalToSchedule(goal.id, {});
      onGoalUpserted(updated);
      setNotice(`已將「${goal.title}」回看提醒排入行事曆（已同步 Google Tasks 若啟用）！`);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "排入行事曆失敗");
    } finally {
      setBusyKey(null);
    }
  };

  const handleLinkHabit = async (e: React.MouseEvent, goal: ReviewGoalResponse) => {
    e.stopPropagation();
    setBusyKey(`habit-${goal.id}`);
    setNotice(null);
    try {
      const updated = await annualReviewApi.linkGoalToHabit(goal.id, {
        frequency_type: "daily",
        target_per_day: 1,
      });
      onGoalUpserted(updated);
      setNotice(`已將「${goal.title}」轉為每日習慣追蹤！`);
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setNotice(`習慣清單中已有同名習慣「${goal.title}」，可直接至習慣追蹤頁繼續打卡喔！`);
      } else {
        setNotice(err instanceof Error ? err.message : "轉為習慣失敗");
      }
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
              <span>第三層：跨年目標閉環（年／月回顧共用）</span>
            </div>
            <p className="text-[11px] text-[var(--wasat-text-muted)] mt-0.5">
              在這裡寫下的目標、下月小實驗與保留做法，每週與月度回顧都會陪你確認與微調。
            </p>
          </div>

          <div className="flex items-center gap-2 text-xs">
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
                {reviewYear + 1} 明年目標 ({goalsNextYear.length})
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
                {reviewYear} 今年對照 ({goalsCurrentYear.length})
              </button>
            </div>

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

        {activeGoals.length === 0 ? (
          <div className="p-6 rounded-2xl border border-dashed border-[var(--wasat-border)] text-center text-xs text-[var(--wasat-text-muted)]">
            {activeYear} 年尚無設定目標。不需要立空泛大志，寫下 1–3 個最想留下的習慣或小實驗就非常足夠。
          </div>
        ) : (
          <div className="space-y-2.5">
            {activeGoals.map((goal) => {
              const st = STATUS_STYLE[goal.status] ?? STATUS_STYLE.active;
              return (
                <div
                  key={goal.id}
                  onClick={() => openEditGoal(goal)}
                  className="p-3.5 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/30 hover:border-[#D97757]/45 transition cursor-pointer flex flex-wrap items-center justify-between gap-3 text-xs"
                >
                  <div className="space-y-1 min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-extrabold text-[var(--wasat-text)]">{goal.title}</span>
                      <span className={`px-2 py-0.5 rounded-lg text-[10px] font-bold ${st.cls}`}>{st.label}</span>
                      <span className="px-2 py-0.5 rounded-lg bg-[var(--wasat-surface)] border border-[var(--wasat-border)] text-[10px] text-[var(--wasat-text-muted)] font-semibold">
                        {TYPE_LABELS[goal.goal_type] ?? goal.goal_type} · {goal.category}
                      </span>
                      {goal.check_in_date && (
                        <span className="text-[10px] font-mono text-[var(--wasat-text-muted)]">
                          回看日 {goal.check_in_date}
                        </span>
                      )}
                    </div>
                    {goal.why_note && (
                      <p className="text-[11px] text-[var(--wasat-text-muted)] line-clamp-2">{goal.why_note}</p>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5 shrink-0">
                    {goal.linked_schedule_id ? (
                      <span className="flex items-center gap-1 px-2.5 py-1 rounded-xl bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F] text-[11px] font-bold">
                        <Check className="w-3 h-3" />
                        <span>已排入行事曆</span>
                      </span>
                    ) : (
                      <button
                        type="button"
                        disabled={busyKey === `sched-${goal.id}`}
                        onClick={(e) => void handleLinkSchedule(e, goal)}
                        className="flex items-center gap-1 px-2.5 py-1 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:border-[#4F8A6E] text-[11px] font-semibold text-[var(--wasat-text)] disabled:opacity-50"
                      >
                        <CalendarClock className="w-3 h-3 text-[#4F8A6E] dark:text-[#6EB08F]" />
                        <span>寫入回看提醒</span>
                      </button>
                    )}

                    {goal.linked_habit_id ? (
                      <span className="flex items-center gap-1 px-2.5 py-1 rounded-xl bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D] text-[11px] font-bold">
                        <Check className="w-3 h-3" />
                        <span>已追蹤習慣</span>
                      </span>
                    ) : (
                      <button
                        type="button"
                        disabled={busyKey === `habit-${goal.id}`}
                        onClick={(e) => void handleLinkHabit(e, goal)}
                        className="flex items-center gap-1 px-2.5 py-1 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:border-[#D97757] text-[11px] font-semibold text-[var(--wasat-text)] disabled:opacity-50"
                      >
                        <Flame className="w-3 h-3 text-[#D97757] dark:text-[#E88D6D]" />
                        <span>轉為習慣追蹤</span>
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {modalOpen && (
        <GoalFormModal
          key={`${editingGoal?.id ?? "new"}-${prefillTitle}`}
          open={modalOpen}
          targetYear={activeYear}
          initial={editingGoal}
          prefillTitle={prefillTitle}
          personaId={selectedPersonaId}
          onClose={() => setModalOpen(false)}
          onSaveCreate={handleCreate}
          onSaveUpdate={handleUpdate}
          onDelete={handleDelete}
        />
      )}
    </WarmInteractiveCard>
  );
};
