import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Check, NotebookPen, X } from "lucide-react";
import type { HabitResponse } from "@/api/habits";
import { habitEntriesApi, type HabitEntryCreateResponse } from "@/api/habitEntries";

interface HabitQuickLogModalProps {
  habit: HabitResponse | null;
  onClose: () => void;
  onLogged: (res: HabitEntryCreateResponse) => Promise<void> | void;
}

export const HabitQuickLogModal: React.FC<HabitQuickLogModalProps> = ({
  habit,
  onClose,
  onLogged,
}) => {
  const [mode, setMode] = useState<"delta" | "progress_to">("delta");
  const [amountInput, setAmountInput] = useState("1");
  const [progressInput, setProgressInput] = useState("");
  const [summary, setSummary] = useState("");
  const [contentMd, setContentMd] = useState("");
  const [metricKey, setMetricKey] = useState("");
  const [metricVal, setMetricVal] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!habit) return;
    const baseTarget = habit.suggested_today && habit.suggested_today > 0
      ? habit.suggested_today
      : habit.target_per_day;
    const remainingToday = Math.max(1, Math.round((baseTarget - (habit.today_amount ?? 0)) * 100) / 100);
    setMode("delta");
    setAmountInput(String(remainingToday));
    setProgressInput(String(Math.round(((habit.total_progress ?? 0) + remainingToday) * 100) / 100));
    setSummary("");
    setContentMd("");
    setMetricKey(habit.log_schema_hint === "workout" ? "weight_kg" : "");
    setMetricVal("");
    setError(null);
  }, [habit]);

  if (!habit || typeof document === "undefined") return null;

  const currentTotal = habit.total_progress ?? 0;
  const parsedProgressTo = Number(progressInput);
  const previewDelta =
    mode === "progress_to" && Number.isFinite(parsedProgressTo)
      ? Math.round((parsedProgressTo - currentTotal) * 100) / 100
      : null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const metrics: Record<string, string | number> = {};
    if (metricKey.trim() && metricVal.trim()) {
      const asNum = Number(metricVal.trim());
      metrics[metricKey.trim()] = Number.isFinite(asNum) ? asNum : metricVal.trim();
    }

    const payload =
      mode === "progress_to"
        ? {
            progress_to: Number(progressInput),
            summary: summary.trim(),
            content_md: contentMd.trim(),
            metrics,
            source: "web" as const,
          }
        : {
            amount: Math.max(0, Number(amountInput) || 0),
            summary: summary.trim(),
            content_md: contentMd.trim(),
            metrics,
            source: "web" as const,
          };

    if (mode === "progress_to" && (!Number.isFinite(payload.progress_to) || (previewDelta ?? 0) <= 0)) {
      setError(`輸入值須大於目前累計進度（${currentTotal} ${habit.unit}）`);
      return;
    }

    setSubmitting(true);
    try {
      const res = await habitEntriesApi.create(habit.id, payload);
      await onLogged(res);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "記錄失敗");
    } finally {
      setSubmitting(false);
    }
  };

  const inputCls =
    "w-full px-3 py-2 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 text-[var(--wasat-text)] outline-none focus:border-[#D97757]";

  return createPortal(
    <div
      role="dialog"
      aria-modal="true"
      aria-label={`記錄 ${habit.name}`}
      className="fixed inset-0 z-[60] flex items-center justify-center bg-black/45 backdrop-blur-sm p-4"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <form
        onSubmit={(e) => void handleSubmit(e)}
        className="w-full max-w-md rounded-3xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] shadow-2xl overflow-hidden text-xs"
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-dashed border-[var(--wasat-border)]">
          <div className="flex items-center gap-2 font-extrabold text-sm text-[var(--wasat-text)] min-w-0">
            <span>{habit.icon}</span>
            <span className="truncate">{habit.name} · 打卡與筆記</span>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-xl text-[var(--wasat-text-muted)] hover:bg-[var(--wasat-surface-muted)]"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 space-y-3.5 max-h-[76vh] overflow-y-auto">
          {error && (
            <div className="p-2.5 rounded-xl bg-[#C4554D]/10 border border-[#C4554D]/30 text-[#C4554D] dark:text-[#E07A73] font-semibold">
              {error}
            </div>
          )}

          {habit.total_target ? (
            <div className="grid grid-cols-2 gap-1.5 p-1 rounded-xl bg-[var(--wasat-surface-muted)]/60 border border-[var(--wasat-border)]">
              <button
                type="button"
                onClick={() => setMode("delta")}
                className={`py-1.5 rounded-lg font-bold transition ${
                  mode === "delta"
                    ? "bg-[var(--wasat-surface)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                    : "text-[var(--wasat-text-muted)]"
                }`}
              >
                輸入本次新增量
              </button>
              <button
                type="button"
                onClick={() => setMode("progress_to")}
                className={`py-1.5 rounded-lg font-bold transition ${
                  mode === "progress_to"
                    ? "bg-[var(--wasat-surface)] text-[#4F8A6E] dark:text-[#6EB08F] shadow-sm"
                    : "text-[var(--wasat-text-muted)]"
                }`}
              >
                輸入目前讀到第幾
              </button>
            </div>
          ) : null}

          {mode === "delta" ? (
            <div className="space-y-1">
              <label className="font-bold text-[var(--wasat-text)]">
                本次完成量（{habit.unit}）
              </label>
              <input
                type="number"
                step="any"
                min={0}
                value={amountInput}
                onChange={(e) => setAmountInput(e.target.value)}
                className={`${inputCls} font-mono text-sm font-bold`}
                required
              />
              {habit.suggested_today ? (
                <p className="text-[11px] text-[var(--wasat-text-muted)]">
                  今日建議 {habit.suggested_today} {habit.unit}（今日已累計 {habit.today_amount ?? 0} {habit.unit}）
                </p>
              ) : null}
            </div>
          ) : (
            <div className="space-y-1">
              <label className="font-bold text-[var(--wasat-text)]">
                目前已累計到達（{habit.unit}）
              </label>
              <input
                type="number"
                step="any"
                min={0}
                value={progressInput}
                onChange={(e) => setProgressInput(e.target.value)}
                className={`${inputCls} font-mono text-sm font-bold`}
                required
              />
              <p className="text-[11px] text-[var(--wasat-text-muted)]">
                目前累計 {currentTotal} / {habit.total_target} {habit.unit}
                {previewDelta !== null && previewDelta > 0
                  ? ` → 本次自動計入 +${previewDelta} ${habit.unit}`
                  : ""}
              </p>
            </div>
          )}

          <div className="space-y-1">
            <label className="font-bold text-[var(--wasat-text)] flex items-center gap-1">
              <NotebookPen className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
              <span>一句話重點／章節標題（選填）</span>
            </label>
            <input
              type="text"
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              placeholder={
                habit.log_schema_hint === "reading"
                  ? "例如：Ch.4 論證結構與反駁技巧"
                  : habit.log_schema_hint === "workout"
                  ? "例如：深蹲 80kg 5×5 狀態不錯"
                  : "留下一句這次的重點或感受"
              }
              className={inputCls}
            />
          </div>

          <div className="space-y-1">
            <label className="font-bold text-[var(--wasat-text)]">完整心得／自由筆記（選填）</label>
            <textarea
              rows={3}
              value={contentMd}
              onChange={(e) => setContentMd(e.target.value)}
              placeholder="支援 Markdown 自由紀錄讀書摘錄、訓練課表或反思..."
              className={`${inputCls} resize-none`}
            />
          </div>

          <div className="grid grid-cols-2 gap-2">
            <input
              type="text"
              value={metricKey}
              onChange={(e) => setMetricKey(e.target.value)}
              placeholder="選填數值指標鍵 (如 weight_kg)"
              className={`${inputCls} font-mono text-[11px]`}
            />
            <input
              type="text"
              value={metricVal}
              onChange={(e) => setMetricVal(e.target.value)}
              placeholder="數值 (如 80)"
              className={`${inputCls} font-mono text-[11px]`}
            />
          </div>
        </div>

        <div className="flex items-center justify-end gap-2 px-5 py-3.5 border-t border-dashed border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/20">
          <button
            type="button"
            onClick={onClose}
            className="px-3.5 py-2 rounded-xl border border-[var(--wasat-border)] text-[var(--wasat-text-muted)] font-semibold"
          >
            取消
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white font-bold shadow-sm disabled:opacity-50"
          >
            <Check className="w-3.5 h-3.5" />
            <span>{submitting ? "寫入中…" : "完成打卡並保存"}</span>
          </button>
        </div>
      </form>
    </div>,
    document.body
  );
};
