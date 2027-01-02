import React, { useState, useEffect } from "react";
import { createPortal } from "react-dom";
import { X } from "lucide-react";
import type { HabitCreate, HabitResponse, LogSchemaHint } from "@/api/habits";
import { HabitAppearanceFields } from "@/components/habits/HabitAppearanceFields";
import { HabitTargetFields } from "@/components/habits/HabitTargetFields";

interface Props {
  open: boolean;
  initialHabit: HabitResponse | null;
  onClose: () => void;
  onSubmit: (payload: HabitCreate) => Promise<void>;
}

export const HabitFormModal: React.FC<Props> = ({
  open,
  initialHabit,
  onClose,
  onSubmit,
}) => {
  const [name, setName] = useState("");
  const [icon, setIcon] = useState("💪");
  const [color, setColor] = useState("#4F8A6E");
  const [unit, setUnit] = useState("次");
  const [targetPerDay, setTargetPerDay] = useState(1);
  const [frequencyType, setFrequencyType] = useState<"daily" | "weekly">("daily");
  const [targetPerWeek, setTargetPerWeek] = useState(4);
  const [endDate, setEndDate] = useState("");
  const [logSchemaHint, setLogSchemaHint] = useState<LogSchemaHint>("general");
  const [totalTarget, setTotalTarget] = useState("");
  const [initialProgress, setInitialProgress] = useState("0");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (initialHabit) {
      setName(initialHabit.name);
      setIcon(initialHabit.icon);
      setColor(initialHabit.color);
      setUnit(initialHabit.unit);
      setTargetPerDay(initialHabit.target_per_day);
      setFrequencyType((initialHabit.frequency_type as "daily" | "weekly") || "daily");
      setTargetPerWeek(initialHabit.target_per_week || 4);
      setEndDate(initialHabit.end_date || "");
      setLogSchemaHint(initialHabit.log_schema_hint || "general");
      setTotalTarget(initialHabit.total_target ? String(initialHabit.total_target) : "");
      setInitialProgress(String(initialHabit.initial_progress ?? 0));
    } else {
      setName("");
      setIcon("💪");
      setColor("#4F8A6E");
      setUnit("次");
      setTargetPerDay(1);
      setFrequencyType("daily");
      setTargetPerWeek(4);
      setEndDate("");
      setLogSchemaHint("general");
      setTotalTarget("");
      setInitialProgress("0");
    }
    setError(null);
  }, [initialHabit, open]);

  if (!open || typeof document === "undefined") return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setError("請輸入習慣名稱");
      return;
    }
    const parsedTotal = totalTarget.trim() ? Number(totalTarget) : null;
    if (parsedTotal !== null && (!Number.isFinite(parsedTotal) || parsedTotal <= 0)) {
      setError("有限總量目標須為大於 0 的數字");
      return;
    }
    const parsedInit = Math.max(0, Number(initialProgress) || 0);

    setSubmitting(true);
    setError(null);
    try {
      await onSubmit({
        name: name.trim(),
        icon: icon.trim() || "✨",
        color,
        unit: unit.trim() || "次",
        target_per_day: Math.max(1, Number(targetPerDay) || 1),
        frequency_type: frequencyType,
        target_per_week: frequencyType === "weekly" ? Math.max(1, Math.min(7, Number(targetPerWeek) || 1)) : null,
        end_date: endDate.trim() ? endDate.trim() : null,
        log_schema_hint: logSchemaHint,
        total_target: parsedTotal,
        initial_progress: parsedInit,
      });
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "儲存失敗");
    } finally {
      setSubmitting(false);
    }
  };

  return createPortal(
    <div
      role="dialog"
      aria-modal="true"
      aria-label={initialHabit ? "編輯習慣設定" : "新增追蹤習慣"}
      className="fixed inset-0 z-[60] flex items-center justify-center bg-black/45 backdrop-blur-sm p-4"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="w-full max-w-lg rounded-3xl bg-[var(--wasat-surface)] border border-[var(--wasat-border)] shadow-2xl overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b border-dashed border-[var(--wasat-border)]">
          <h2 className="text-base font-extrabold text-[var(--wasat-text)]">
            {initialHabit ? "編輯習慣設定" : "新增追蹤習慣"}
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-xl text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] hover:bg-[var(--wasat-surface-muted)]"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4 text-xs max-h-[78vh] overflow-y-auto">
          {error && (
            <div className="p-2.5 rounded-xl bg-[#C4554D]/10 border border-[#C4554D]/30 text-[#C4554D] dark:text-[#E07A73] font-semibold">
              {error}
            </div>
          )}

          <div className="space-y-1.5">
            <label className="font-bold text-[var(--wasat-text)]">習慣名稱</label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="例如：每日閱讀《說理》、重訓健身、慢跑"
              className="w-full px-3 py-2 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 text-[var(--wasat-text)] outline-none focus:border-[#D97757]"
              required
            />
          </div>

          <HabitAppearanceFields
            icon={icon}
            color={color}
            onChangeIcon={setIcon}
            onChangeColor={setColor}
          />

          <HabitTargetFields
            frequencyType={frequencyType}
            targetPerDay={targetPerDay}
            targetPerWeek={targetPerWeek}
            unit={unit}
            endDate={endDate}
            logSchemaHint={logSchemaHint}
            totalTarget={totalTarget}
            initialProgress={initialProgress}
            onChangeFrequencyType={setFrequencyType}
            onChangeTargetPerDay={setTargetPerDay}
            onChangeTargetPerWeek={setTargetPerWeek}
            onChangeUnit={setUnit}
            onChangeEndDate={setEndDate}
            onChangeLogSchemaHint={setLogSchemaHint}
            onChangeTotalTarget={setTotalTarget}
            onChangeInitialProgress={setInitialProgress}
          />

          <div className="flex items-center justify-end gap-2 pt-3 border-t border-dashed border-[var(--wasat-border)]">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl border border-[var(--wasat-border)] text-[var(--wasat-text-muted)] hover:bg-[var(--wasat-surface-muted)] font-semibold"
            >
              取消
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-4 py-2 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white font-bold shadow-sm disabled:opacity-50"
            >
              {submitting ? "儲存中..." : initialHabit ? "儲存變更" : "建立習慣"}
            </button>
          </div>
        </form>
      </div>
    </div>,
    document.body
  );
};
