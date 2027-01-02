import React from "react";
import { BookOpen } from "lucide-react";
import type { LogSchemaHint } from "@/api/habits";
import { WarmDatePicker } from "@/components/common/WarmDatePicker";

const PRESET_UNITS = ["次", "頁", "分鐘", "公里", "組", "杯"];

const SCHEMA_HINT_OPTIONS: ReadonlyArray<{ value: LogSchemaHint; label: string }> = [
  { value: "general", label: "一般" },
  { value: "reading", label: "閱讀" },
  { value: "workout", label: "健身" },
  { value: "study", label: "學習" },
  { value: "custom", label: "自訂" },
];

interface HabitTargetFieldsProps {
  frequencyType: "daily" | "weekly";
  targetPerDay: number;
  targetPerWeek: number;
  unit: string;
  endDate: string;
  logSchemaHint: LogSchemaHint;
  totalTarget: string;
  initialProgress: string;
  onChangeFrequencyType: (val: "daily" | "weekly") => void;
  onChangeTargetPerDay: (val: number) => void;
  onChangeTargetPerWeek: (val: number) => void;
  onChangeUnit: (val: string) => void;
  onChangeEndDate: (val: string) => void;
  onChangeLogSchemaHint: (val: LogSchemaHint) => void;
  onChangeTotalTarget: (val: string) => void;
  onChangeInitialProgress: (val: string) => void;
}

export const HabitTargetFields: React.FC<HabitTargetFieldsProps> = ({
  frequencyType,
  targetPerDay,
  targetPerWeek,
  unit,
  endDate,
  logSchemaHint,
  totalTarget,
  initialProgress,
  onChangeFrequencyType,
  onChangeTargetPerDay,
  onChangeTargetPerWeek,
  onChangeUnit,
  onChangeEndDate,
  onChangeLogSchemaHint,
  onChangeTotalTarget,
  onChangeInitialProgress,
}) => {
  const inputCls =
    "w-full px-3 py-2 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 text-[var(--wasat-text)] outline-none focus:border-[#D97757]";

  return (
    <div className="space-y-3.5">
      <div className="space-y-1.5">
        <label className="font-bold text-[var(--wasat-text)]">目標頻率模式</label>
        <div className="grid grid-cols-2 gap-2">
          {(
            [
              { value: "daily", label: "每日目標" },
              { value: "weekly", label: "每週彈性目標" },
            ] as const
          ).map((opt) => (
            <button
              key={opt.value}
              type="button"
              onClick={() => onChangeFrequencyType(opt.value)}
              className={`py-2 px-3 rounded-xl border text-center font-bold transition ${
                frequencyType === opt.value
                  ? "border-[#D97757] bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D]"
                  : "border-[var(--wasat-border)] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {frequencyType === "weekly" && (
        <div className="space-y-1.5 p-3 rounded-xl bg-[var(--wasat-surface-muted)]/40 border border-[var(--wasat-border)]">
          <label className="font-bold text-[var(--wasat-text)]">每週目標天數（1～7 天）</label>
          <div className="flex items-center gap-2">
            <input
              type="number"
              min={1}
              max={7}
              value={targetPerWeek}
              onChange={(e) => onChangeTargetPerWeek(Math.max(1, Math.min(7, Number(e.target.value) || 1)))}
              className="w-20 px-3 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] font-mono text-[var(--wasat-text)] outline-none focus:border-[#D97757]"
            />
            <span className="text-[var(--wasat-text-muted)] text-[11px]">
              天／週（達標天數即延續每週連勝）
            </span>
          </div>
        </div>
      )}

      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-1.5">
          <label className="font-bold text-[var(--wasat-text)]">
            {frequencyType === "weekly" ? "單次建議量" : "每日目標數值"}
          </label>
          <input
            type="number"
            min={1}
            max={10000}
            value={targetPerDay}
            onChange={(e) => onChangeTargetPerDay(Math.max(1, Number(e.target.value) || 1))}
            className={`${inputCls} font-mono`}
          />
        </div>

        <div className="space-y-1.5">
          <label className="font-bold text-[var(--wasat-text)]">計量單位</label>
          <input
            type="text"
            value={unit}
            onChange={(e) => onChangeUnit(e.target.value)}
            className={inputCls}
          />
          <div className="flex flex-wrap gap-1 pt-0.5">
            {PRESET_UNITS.map((u) => (
              <button
                key={u}
                type="button"
                onClick={() => onChangeUnit(u)}
                className={`px-2 py-0.5 rounded-md text-[10px] font-semibold transition ${
                  unit === u
                    ? "bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D]"
                    : "bg-[var(--wasat-surface-muted)] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
                }`}
              >
                {u}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="p-3.5 rounded-2xl border border-dashed border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/25 space-y-3">
        <div className="flex items-center gap-1.5 font-extrabold text-[var(--wasat-text)]">
          <BookOpen className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
          <span>有限總量專案與筆記類型（選填，例如讀完一本書）</span>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {SCHEMA_HINT_OPTIONS.map((opt) => (
            <button
              key={opt.value}
              type="button"
              onClick={() => onChangeLogSchemaHint(opt.value)}
              className={`px-2.5 py-1 rounded-lg border text-[11px] font-bold transition ${
                logSchemaHint === opt.value
                  ? "border-[#4F8A6E] bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F]"
                  : "border-[var(--wasat-border)] bg-[var(--wasat-surface)] text-[var(--wasat-text-muted)]"
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div className="space-y-1">
            <label className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">
              有限總量目標（留空＝長期習慣）
            </label>
            <input
              type="number"
              min={0}
              step="any"
              value={totalTarget}
              onChange={(e) => onChangeTotalTarget(e.target.value)}
              placeholder={`例：320（${unit || "頁"}）`}
              className={`${inputCls} font-mono`}
            />
          </div>
          <div className="space-y-1">
            <label className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">
              起始已完成量（如已讀 40 頁）
            </label>
            <input
              type="number"
              min={0}
              step="any"
              value={initialProgress}
              onChange={(e) => onChangeInitialProgress(e.target.value)}
              placeholder="0"
              className={`${inputCls} font-mono`}
            />
          </div>
        </div>
      </div>

      <div className="space-y-1.5">
        <label className="font-bold text-[var(--wasat-text)]">
          目標截止日期（選填；搭配有限總量自動計算每日動態配速）
        </label>
        <WarmDatePicker
          value={endDate}
          onChange={onChangeEndDate}
          allowClear
          placeholder="長期無期限"
          className="w-full py-2"
        />
      </div>
    </div>
  );
};
