import React, { useState } from "react";
import type { ProactiveRuleCreate } from "@/api/proactive";
import { WarmSelect } from "@/components/common/WarmSelect";

const TRIGGER_OPTIONS = [
  { value: "interval", label: "每隔 N 分鐘 (interval)" },
  { value: "daily", label: "每日固定時間 (daily)" },
  { value: "weekly", label: "每週固定日 (weekly)" },
  { value: "monthly", label: "每月固定日 (monthly)" },
];

export const RULE_TYPE_LABELS: Record<string, string> = {
  hydration: "💧 喝水伸展",
  checkin: "☀️ 近況關懷",
  finance_review: "💰 睡前記帳回顧",
  weekly_review: "📅 每週生活回顧",
  monthly_review: "📊 每月總結回顧",
  habit_nudge: "🔥 習慣打卡提醒",
  custom: "✨ 自訂陪伴",
};

export const DOW_OPTIONS = [
  { value: "mon", label: "週一" },
  { value: "tue", label: "週二" },
  { value: "wed", label: "週三" },
  { value: "thu", label: "週四" },
  { value: "fri", label: "週五" },
  { value: "sat", label: "週六" },
  { value: "sun", label: "週日" },
];

interface Props {
  onCreate: (payload: ProactiveRuleCreate) => Promise<void>;
}

export const ProactiveRuleForm: React.FC<Props> = ({ onCreate }) => {
  const [name, setName] = useState("");
  const [ruleType, setRuleType] = useState("checkin");
  const [triggerType, setTriggerType] = useState("daily");
  const [intervalMinutes, setIntervalMinutes] = useState(60);
  const [timeOfDay, setTimeOfDay] = useState("15:00");
  const [dayOfWeek, setDayOfWeek] = useState("sun");
  const [dayOfMonth, setDayOfMonth] = useState(1);
  const [promptHint, setPromptHint] = useState("");
  const [deskOnly, setDeskOnly] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setSubmitting(true);
    try {
      await onCreate({
        name: name.trim(),
        rule_type: ruleType,
        trigger_type: triggerType,
        interval_minutes: triggerType === "interval" ? intervalMinutes : null,
        time_of_day: triggerType !== "interval" ? timeOfDay : null,
        day_of_week: triggerType === "weekly" ? dayOfWeek : null,
        day_of_month: triggerType === "monthly" ? dayOfMonth : null,
        prompt_hint: promptHint.trim(),
        enabled: true,
        desk_only: deskOnly,
      });
      setName("");
      setPromptHint("");
      setDeskOnly(false);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="p-4 rounded-xl border border-[#D97757]/25 bg-[var(--wasat-accent-soft)] space-y-3 text-xs"
    >
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <input
          type="text"
          placeholder="規則名稱（例：每月財務與習慣總結）"
          value={name}
          onChange={(e) => setName(e.target.value)}
          className="px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
          required
        />
        <WarmSelect
          size="sm"
          ariaLabel="規則類型"
          value={ruleType}
          options={Object.entries(RULE_TYPE_LABELS).map(([k, label]) => ({ value: k, label }))}
          onChange={(next) => {
            setRuleType(next);
            setDeskOnly(next === "hydration");
          }}
        />
        <WarmSelect
          size="sm"
          ariaLabel="觸發頻率"
          value={triggerType}
          options={TRIGGER_OPTIONS}
          onChange={setTriggerType}
        />
      </div>

      <div className="flex flex-wrap items-center gap-3">
        {triggerType === "interval" ? (
          <label className="flex items-center gap-1.5">
            <span>間隔分鐘:</span>
            <input
              type="number"
              min={5}
              max={1440}
              value={intervalMinutes}
              onChange={(e) => setIntervalMinutes(Number(e.target.value) || 60)}
              className="w-20 px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono"
            />
          </label>
        ) : (
          <>
            {triggerType === "weekly" && (
              <div className="w-24">
                <WarmSelect
                  size="sm"
                  ariaLabel="每週固定日"
                  value={dayOfWeek}
                  options={DOW_OPTIONS}
                  onChange={setDayOfWeek}
                />
              </div>
            )}
            {triggerType === "monthly" && (
              <label className="flex items-center gap-1">
                <span>每月第</span>
                <input
                  type="number"
                  min={1}
                  max={28}
                  value={dayOfMonth}
                  onChange={(e) => setDayOfMonth(Number(e.target.value) || 1)}
                  className="w-16 px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono"
                />
                <span>日</span>
              </label>
            )}
            <input
              type="time"
              value={timeOfDay}
              onChange={(e) => setTimeOfDay(e.target.value)}
              className="px-2.5 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono"
            />
          </>
        )}
        <input
          type="text"
          placeholder="人設關懷提示詞指引 (Prompt Hint)..."
          value={promptHint}
          onChange={(e) => setPromptHint(e.target.value)}
          className="flex-1 min-w-[200px] px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
        />
        <label className="inline-flex items-center gap-1.5 text-slate-600 dark:text-slate-300 cursor-pointer">
          <input
            type="checkbox"
            checked={deskOnly}
            onChange={(e) => setDeskOnly(e.target.checked)}
            className="w-3.5 h-3.5 rounded text-indigo-600"
          />
          <span>🖥️ 僅桌前空檔提醒</span>
        </label>
        <button
          type="submit"
          disabled={submitting}
          className="px-4 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white font-bold disabled:opacity-50 transition-colors"
        >
          {submitting ? "儲存中..." : "儲存規則"}
        </button>
      </div>
    </form>
  );
};
