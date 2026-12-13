import React, { useState, useEffect } from "react";
import { X } from "lucide-react";
import type { HabitCreate, HabitResponse } from "@/api/habits";

interface Props {
  open: boolean;
  initialHabit: HabitResponse | null;
  onClose: () => void;
  onSubmit: (payload: HabitCreate) => Promise<void>;
}

const PRESET_ICONS = ["💪", "📚", "💧", "🧘", "🏃", "🍎", "💤", "🎸", "✍️", "✨"];
const PRESET_COLORS = [
  "#22C55E",
  "#10B981",
  "#3B82F6",
  "#6366F1",
  "#A855F7",
  "#EC4899",
  "#F97316",
  "#EAB308",
];
const PRESET_UNITS = ["次", "分鐘", "杯", "頁", "公里"];

export const HabitFormModal: React.FC<Props> = ({
  open,
  initialHabit,
  onClose,
  onSubmit,
}) => {
  const [name, setName] = useState("");
  const [icon, setIcon] = useState("💪");
  const [color, setColor] = useState("#22C55E");
  const [unit, setUnit] = useState("次");
  const [targetPerDay, setTargetPerDay] = useState(1);
  const [frequencyType, setFrequencyType] = useState<"daily" | "weekly">("daily");
  const [targetPerWeek, setTargetPerWeek] = useState(4);
  const [endDate, setEndDate] = useState("");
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
    } else {
      setName("");
      setIcon("💪");
      setColor("#22C55E");
      setUnit("次");
      setTargetPerDay(1);
      setFrequencyType("daily");
      setTargetPerWeek(4);
      setEndDate("");
    }
    setError(null);
  }, [initialHabit, open]);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setError("請輸入習慣名稱");
      return;
    }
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
      });
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "儲存失敗");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
      <div className="w-full max-w-md rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-2xl overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-200 dark:border-slate-800">
          <h2 className="text-base font-extrabold">
            {initialHabit ? "編輯習慣設定" : "新增追蹤習慣"}
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4 text-xs">
          {error && (
            <div className="p-2.5 rounded-xl bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-800 text-rose-600 dark:text-rose-300 font-medium">
              {error}
            </div>
          )}

          <div className="space-y-1.5">
            <label className="font-bold text-slate-700 dark:text-slate-300">
              習慣名稱
            </label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="例如：重訓健身、閱讀 30 分鐘、喝水 2000cc"
              className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
              required
            />
          </div>

          <div className="space-y-1.5">
            <label className="font-bold text-slate-700 dark:text-slate-300">
              代表圖示 (Emoji)
            </label>
            <div className="flex items-center gap-2 flex-wrap">
              {PRESET_ICONS.map((em) => (
                <button
                  key={em}
                  type="button"
                  onClick={() => setIcon(em)}
                  className={`w-8 h-8 rounded-xl text-base flex items-center justify-center border transition-all ${
                    icon === em
                      ? "border-indigo-500 bg-indigo-50 dark:bg-indigo-950/80 scale-105"
                      : "border-slate-200 dark:border-slate-800 hover:bg-slate-100 dark:hover:bg-slate-800"
                  }`}
                >
                  {em}
                </button>
              ))}
              <input
                type="text"
                value={icon}
                onChange={(e) => setIcon(e.target.value)}
                maxLength={4}
                className="w-14 px-2 py-1.5 text-center rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <label className="font-bold text-slate-700 dark:text-slate-300">
              熱力圖主題色系
            </label>
            <div className="flex items-center gap-2 flex-wrap">
              {PRESET_COLORS.map((hex) => (
                <button
                  key={hex}
                  type="button"
                  onClick={() => setColor(hex)}
                  className={`w-7 h-7 rounded-full border-2 transition-transform ${
                    color.toUpperCase() === hex
                      ? "border-slate-900 dark:border-white scale-110"
                      : "border-transparent"
                  }`}
                  style={{ backgroundColor: hex }}
                />
              ))}
            </div>
          </div>

          <div className="space-y-1.5">
            <label className="font-bold text-slate-700 dark:text-slate-300">目標頻率模式</label>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setFrequencyType("daily")}
                className={`py-2 px-3 rounded-xl border text-center font-bold transition ${
                  frequencyType === "daily"
                    ? "border-indigo-600 bg-indigo-50 text-indigo-700 dark:bg-indigo-950/70 dark:text-indigo-300"
                    : "border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-400"
                }`}
              >
                每日目標
              </button>
              <button
                type="button"
                onClick={() => setFrequencyType("weekly")}
                className={`py-2 px-3 rounded-xl border text-center font-bold transition ${
                  frequencyType === "weekly"
                    ? "border-indigo-600 bg-indigo-50 text-indigo-700 dark:bg-indigo-950/70 dark:text-indigo-300"
                    : "border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-400"
                }`}
              >
                每週彈性目標
              </button>
            </div>
          </div>

          {frequencyType === "weekly" ? (
            <div className="space-y-1.5 p-3 rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700">
              <label className="font-bold text-slate-700 dark:text-slate-300">每週目標天數（1～7 天）</label>
              <div className="flex items-center gap-2">
                <input
                  type="number"
                  min={1}
                  max={7}
                  value={targetPerWeek}
                  onChange={(e) => setTargetPerWeek(Math.max(1, Math.min(7, Number(e.target.value) || 1)))}
                  className="w-24 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono"
                />
                <span className="text-slate-500 text-xs">天／週（例如每週完成 4 天即算本週達標）</span>
              </div>
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <label className="font-bold text-slate-700 dark:text-slate-300">
                  每日目標數值
                </label>
                <input
                  type="number"
                  min={1}
                  max={10000}
                  value={targetPerDay}
                  onChange={(e) => setTargetPerDay(Math.max(1, Number(e.target.value) || 1))}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono"
                />
              </div>

              <div className="space-y-1.5">
                <label className="font-bold text-slate-700 dark:text-slate-300">
                  計量單位
                </label>
                <div className="flex gap-1.5">
                  <input
                    type="text"
                    value={unit}
                    onChange={(e) => setUnit(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
                  />
                </div>
                <div className="flex flex-wrap gap-1 pt-1">
                  {PRESET_UNITS.map((u) => (
                    <button
                      key={u}
                      type="button"
                      onClick={() => setUnit(u)}
                      className="px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-800 text-[10px] hover:bg-indigo-50 dark:hover:bg-indigo-950"
                    >
                      {u}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          <div className="space-y-1.5">
            <label className="font-bold text-slate-700 dark:text-slate-300">
              目標截止日期（選填，留空代表長期無期限習慣）
            </label>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono"
            />
          </div>

          <div className="flex items-center justify-end gap-2 pt-3 border-t border-slate-200 dark:border-slate-800">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 font-semibold"
            >
              取消
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold shadow-sm disabled:opacity-50"
            >
              {submitting ? "儲存中..." : initialHabit ? "儲存變更" : "建立習慣"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
