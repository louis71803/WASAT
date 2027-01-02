import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Flame, Link2, Plus, X } from "lucide-react";
import { annualReviewApi, type ReviewGoalResponse } from "@/api/annualReview";
import { habitsApi, type HabitResponse } from "@/api/habits";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";

interface GoalLinkHabitPopoverProps {
  goal: ReviewGoalResponse | null;
  onClose: () => void;
  onLinked: (updated: ReviewGoalResponse) => void;
}

export const GoalLinkHabitPopover: React.FC<GoalLinkHabitPopoverProps> = ({
  goal,
  onClose,
  onLinked,
}) => {
  const [mode, setMode] = useState<"existing" | "new">("existing");
  const [habits, setHabits] = useState<HabitResponse[]>([]);
  const [selectedHabitId, setSelectedHabitId] = useState<string>("");
  const [newName, setNewName] = useState(goal?.title.slice(0, 50) ?? "");
  const [freq, setFreq] = useState<"daily" | "weekly">("daily");
  const [targetPerDay, setTargetPerDay] = useState(1);
  const [unit, setUnit] = useState("次");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!goal) return;
    setNewName(goal.title.slice(0, 50));
    setError(null);
    void habitsApi
      .list(false)
      .then((list) => {
        setHabits(list);
        if (list.length > 0) {
          setSelectedHabitId(String(goal.linked_habit_id ?? list[0].id));
          setMode("existing");
        } else {
          setMode("new");
        }
      })
      .catch(() => setMode("new"));
  }, [goal]);

  if (!goal) return null;

  const habitOptions: WarmSelectOption[] = habits.map((h) => ({
    value: String(h.id),
    label: `${h.icon} ${h.name}${h.total_target ? ` (${h.total_progress ?? 0}/${h.total_target} ${h.unit})` : ""}`,
  }));

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const updated =
        mode === "existing"
          ? await annualReviewApi.linkGoalToHabit(goal.id, {
              existing_habit_id: Number(selectedHabitId),
            })
          : await annualReviewApi.linkGoalToHabit(goal.id, {
              name: newName.trim() || goal.title.slice(0, 50),
              frequency_type: freq,
              target_per_day: Math.max(1, targetPerDay),
              target_per_week: freq === "weekly" ? 3 : null,
              unit: unit.trim() || "次",
            });
      onLinked(updated);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "連結習慣失敗");
    } finally {
      setBusy(false);
    }
  };

  return createPortal(
    <div
      className="fixed inset-0 z-[70] flex items-center justify-center bg-black/45 backdrop-blur-sm p-4"
      role="dialog"
      aria-modal="true"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <form
        onSubmit={(e) => void handleSubmit(e)}
        className="w-full max-w-md rounded-3xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] shadow-2xl overflow-hidden text-xs"
      >
        <div className="flex items-center justify-between px-5 py-3.5 border-b border-dashed border-[var(--wasat-border)]">
          <div className="flex items-center gap-2 font-extrabold text-sm text-[var(--wasat-text)]">
            <Flame className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
            <span>連結習慣追蹤</span>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-xl text-[var(--wasat-text-muted)] hover:bg-[var(--wasat-surface-muted)]"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 space-y-3.5">
          <p className="text-[11px] text-[var(--wasat-text-muted)]">
            為目標「<span className="font-bold text-[var(--wasat-text)]">{goal.title}</span>」綁定每日／每週打卡習慣，即時同步連勝與總進度。
          </p>

          <div className="flex items-center gap-1 p-1 rounded-xl bg-[var(--wasat-surface-muted)] border border-[var(--wasat-border)] font-bold">
            <button
              type="button"
              disabled={habits.length === 0}
              onClick={() => setMode("existing")}
              className={`flex-1 flex items-center justify-center gap-1 py-1.5 rounded-lg transition disabled:opacity-40 ${
                mode === "existing"
                  ? "bg-[var(--wasat-surface)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                  : "text-[var(--wasat-text-muted)]"
              }`}
            >
              <Link2 className="w-3.5 h-3.5" />
              <span>🔗 關聯既有習慣 ({habits.length})</span>
            </button>
            <button
              type="button"
              onClick={() => setMode("new")}
              className={`flex-1 flex items-center justify-center gap-1 py-1.5 rounded-lg transition ${
                mode === "new"
                  ? "bg-[var(--wasat-surface)] text-[#4F8A6E] dark:text-[#6EB08F] shadow-sm"
                  : "text-[var(--wasat-text-muted)]"
              }`}
            >
              <Plus className="w-3.5 h-3.5" />
              <span>✨ 新建習慣</span>
            </button>
          </div>

          {mode === "existing" ? (
            <div className="space-y-1">
              <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">
                選擇要關聯的追蹤中習慣
              </span>
              <WarmSelect
                value={selectedHabitId}
                options={habitOptions}
                onChange={setSelectedHabitId}
                className="w-full"
              />
            </div>
          ) : (
            <div className="space-y-2.5">
              <label className="block space-y-1">
                <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">習慣名稱</span>
                <input
                  type="text"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 text-[var(--wasat-text)] outline-none focus:border-[#D97757]"
                />
              </label>
              <div className="grid grid-cols-3 gap-2">
                <div className="space-y-1">
                  <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">頻率</span>
                  <WarmSelect
                    value={freq}
                    options={[
                      { value: "daily", label: "每日" },
                      { value: "weekly", label: "每週" },
                    ]}
                    onChange={(v) => setFreq(v as "daily" | "weekly")}
                    className="w-full"
                  />
                </div>
                <label className="block space-y-1">
                  <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">單次目標</span>
                  <input
                    type="number"
                    min={1}
                    value={targetPerDay}
                    onChange={(e) => setTargetPerDay(Number(e.target.value) || 1)}
                    className="w-full px-2.5 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 text-[var(--wasat-text)]"
                  />
                </label>
                <label className="block space-y-1">
                  <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">單位</span>
                  <input
                    type="text"
                    value={unit}
                    onChange={(e) => setUnit(e.target.value)}
                    className="w-full px-2.5 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 text-[var(--wasat-text)]"
                  />
                </label>
              </div>
            </div>
          )}

          {error && <div className="text-[11px] font-semibold text-rose-600 dark:text-rose-400">{error}</div>}
        </div>

        <div className="flex items-center justify-end gap-2 px-5 py-3 border-t border-dashed border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/25">
          <button
            type="button"
            onClick={onClose}
            className="px-3.5 py-1.5 rounded-xl border border-[var(--wasat-border)] text-[var(--wasat-text-muted)] font-semibold"
          >
            取消
          </button>
          <button
            type="submit"
            disabled={busy || (mode === "existing" && !selectedHabitId)}
            className="px-4 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white font-bold shadow-sm disabled:opacity-50"
          >
            {busy ? "處理中…" : mode === "existing" ? "確認關聯" : "建立並連結"}
          </button>
        </div>
      </form>
    </div>,
    document.body
  );
};
