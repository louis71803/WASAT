import React, { useState } from "react";
import { createPortal } from "react-dom";
import { Check, Target, Trash2, X } from "lucide-react";
import {
  type GoalMissReason,
  type GoalStatus,
  type GoalType,
  type ReviewGoalCreate,
  type ReviewGoalResponse,
  type ReviewGoalUpdate,
} from "@/api/annualReview";
import { WarmDatePicker } from "@/components/common/WarmDatePicker";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";

const GOAL_TYPE_OPTIONS: WarmSelectOption[] = [
  { value: "annual_goal", label: "年度核心目標" },
  { value: "monthly_experiment", label: "下月最小實驗（Q28）" },
  { value: "keep_practice", label: "明年保留好做法（Q26）" },
];

const CATEGORY_OPTIONS: WarmSelectOption[] = [
  { value: "工作與學習", label: "工作與學習" },
  { value: "運動與健康", label: "運動與健康" },
  { value: "財務理財", label: "財務理財" },
  { value: "人際與關係", label: "人際與關係" },
  { value: "留學與行政", label: "留學與行政" },
  { value: "生活與日常", label: "生活與日常" },
  { value: "自我成長", label: "自我成長" },
];

const STATUS_OPTIONS: WarmSelectOption[] = [
  { value: "active", label: "進行中" },
  { value: "completed", label: "已完成" },
  { value: "adjusted", label: "已調整方向" },
  { value: "dropped", label: "主動放下" },
];

const MISS_REASON_OPTIONS: WarmSelectOption[] = [
  { value: "", label: "無 / 尚未歸因" },
  { value: "optimistic", label: "預估太樂觀" },
  { value: "priority", label: "優先級錯置" },
  { value: "external", label: "外部變動" },
  { value: "adjusted", label: "主動調整方向" },
];

interface GoalFormModalProps {
  open: boolean;
  targetYear: number;
  initial?: ReviewGoalResponse | null;
  prefillTitle?: string;
  prefillGoalType?: GoalType;
  onClose: () => void;
  onSaveCreate: (payload: ReviewGoalCreate) => Promise<void>;
  onSaveUpdate: (goalId: number, payload: ReviewGoalUpdate) => Promise<void>;
  onDelete?: (goalId: number) => Promise<void>;
}

export const GoalFormModal: React.FC<GoalFormModalProps> = ({
  open,
  targetYear,
  initial,
  prefillTitle = "",
  prefillGoalType = "annual_goal",
  onClose,
  onSaveCreate,
  onSaveUpdate,
  onDelete,
}) => {
  const [title, setTitle] = useState(initial?.title ?? prefillTitle);
  const [goalType, setGoalType] = useState<GoalType>(initial?.goal_type ?? prefillGoalType);
  const [category, setCategory] = useState(initial?.category ?? "自我成長");
  const [whyNote, setWhyNote] = useState(initial?.why_note ?? "");
  const [checkInDate, setCheckInDate] = useState(initial?.check_in_date ?? "");
  const [status, setStatus] = useState<GoalStatus>(initial?.status ?? "active");
  const [missReason, setMissReason] = useState<string>(initial?.miss_reason ?? "");
  const [reflectionNote, setReflectionNote] = useState(initial?.reflection_note ?? "");
  const [saving, setSaving] = useState(false);
  const [confirmDel, setConfirmDel] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) {
      setError("請輸入目標標題");
      return;
    }
    setSaving(true);
    setError(null);
    const parsedReason: GoalMissReason | null =
      missReason ? (missReason as GoalMissReason) : null;
    try {
      if (initial) {
        await onSaveUpdate(initial.id, {
          title: title.trim(),
          goal_type: goalType,
          category,
          why_note: whyNote.trim(),
          check_in_date: checkInDate || null,
          status,
          miss_reason: parsedReason,
          reflection_note: reflectionNote.trim(),
        });
      } else {
        await onSaveCreate({
          target_year: targetYear,
          title: title.trim(),
          goal_type: goalType,
          category,
          why_note: whyNote.trim(),
          check_in_date: checkInDate || null,
          status,
          miss_reason: parsedReason,
          reflection_note: reflectionNote.trim(),
        });
      }
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "儲存目標失敗");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!initial || !onDelete) return;
    setSaving(true);
    try {
      await onDelete(initial.id);
      onClose();
    } finally {
      setSaving(false);
    }
  };

  return createPortal(
    <div
      className="fixed inset-0 z-[60] flex items-center justify-center bg-black/45 backdrop-blur-sm p-4"
      role="dialog"
      aria-modal="true"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <form
        onSubmit={(e) => void handleSubmit(e)}
        className="w-full max-w-lg rounded-3xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] shadow-2xl overflow-hidden text-xs"
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-dashed border-[var(--wasat-border)]">
          <div className="flex items-center gap-2 font-extrabold text-sm text-[var(--wasat-text)]">
            <Target className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
            <span>{initial ? `編輯 ${initial.target_year} 目標` : `新增 ${targetYear} 跨年目標`}</span>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-xl text-[var(--wasat-text-muted)] hover:bg-[var(--wasat-surface-muted)]"
            aria-label="關閉"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 space-y-3 max-h-[72vh] overflow-y-auto">
          <label className="block space-y-1">
            <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">目標或實驗標題</span>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="例如：每週重訓三次 / 23:30 放手機實驗"
              className="w-full px-3 py-2 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 text-[var(--wasat-text)] outline-none focus:border-[#D97757]"
            />
          </label>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="space-y-1">
              <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">類型</span>
              <WarmSelect value={goalType} options={GOAL_TYPE_OPTIONS} onChange={(v) => setGoalType(v as GoalType)} className="w-full" />
            </div>
            <div className="space-y-1">
              <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">分類</span>
              <WarmSelect value={category} options={CATEGORY_OPTIONS} onChange={setCategory} className="w-full" />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="space-y-1">
              <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">Q30 回看日期（選填）</span>
              <WarmDatePicker value={checkInDate} onChange={setCheckInDate} placeholder="選擇回看日" className="w-full" />
            </div>
            <div className="space-y-1">
              <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">狀態</span>
              <WarmSelect value={status} options={STATUS_OPTIONS} onChange={(v) => setStatus(v as GoalStatus)} className="w-full" />
            </div>
          </div>

          <label className="block space-y-1">
            <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">為什麼這件事重要？（選填）</span>
            <textarea
              rows={2}
              value={whyNote}
              onChange={(e) => setWhyNote(e.target.value)}
              placeholder="寫下初衷，月度回顧時會自動提醒自己"
              className="w-full px-3 py-2 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 text-[var(--wasat-text)] outline-none focus:border-[#D97757] resize-none"
            />
          </label>

          {initial && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="space-y-1">
                <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">系統歸因標籤（不責怪意志力）</span>
                <WarmSelect value={missReason} options={MISS_REASON_OPTIONS} onChange={setMissReason} className="w-full" />
              </div>
              <label className="block space-y-1">
                <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">進度／修正備註</span>
                <input
                  type="text"
                  value={reflectionNote}
                  onChange={(e) => setReflectionNote(e.target.value)}
                  placeholder="最近調整了什麼做法？"
                  className="w-full px-3 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 text-[var(--wasat-text)] outline-none focus:border-[#D97757]"
                />
              </label>
            </div>
          )}

          {error && <div className="text-[11px] font-semibold text-rose-600 dark:text-rose-400">{error}</div>}
        </div>

        <div className="flex items-center justify-between px-5 py-3.5 border-t border-dashed border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/25">
          <div>
            {initial && onDelete && (
              confirmDel ? (
                <button
                  type="button"
                  onClick={() => void handleDelete()}
                  disabled={saving}
                  className="px-3 py-1.5 rounded-xl bg-rose-600 text-white font-bold"
                >
                  確認刪除
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => setConfirmDel(true)}
                  className="flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-rose-600 hover:bg-rose-500/10 font-semibold"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  <span>刪除</span>
                </button>
              )
            )}
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onClose}
              className="px-3.5 py-1.5 rounded-xl border border-[var(--wasat-border)] text-[var(--wasat-text-muted)] font-semibold"
            >
              取消
            </button>
            <button
              type="submit"
              disabled={saving}
              className="flex items-center gap-1.5 px-4 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white font-bold shadow-sm disabled:opacity-50"
            >
              <Check className="w-3.5 h-3.5" />
              <span>{saving ? "儲存中…" : "儲存目標"}</span>
            </button>
          </div>
        </div>
      </form>
    </div>,
    document.body
  );
};
