import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { CalendarRange, Save, Trash2, X } from "lucide-react";
import { schedulerApi, type ScheduleItemResponse } from "@/api/scheduler";
import { WarmDatePicker } from "@/components/common/WarmDatePicker";
import { WarmSelect } from "@/components/common/WarmSelect";
import {
  buildScheduleCategoryOptions,
  CUSTOM_CATEGORY_SENTINEL,
  normalizeCategoryForSelect,
  UNCATEGORIZED_VALUE,
} from "@/utils/scheduleCategories";

interface Props {
  item: ScheduleItemResponse | null;
  onClose: () => void;
  onSaved: () => Promise<void>;
}

const STATUS_OPTIONS = [
  { value: "pending", label: "待進行 (pending)" },
  { value: "done", label: "已完成 (done)" },
  { value: "cancelled", label: "已取消 (cancelled)" },
];

function parseDateAndTime(raw: string | null): { datePart: string; timePart: string } {
  if (!raw || !raw.trim()) return { datePart: "", timePart: "" };
  const text = raw.trim();
  const dateOnly = /^(\d{4}-\d{2}-\d{2})$/.exec(text);
  if (dateOnly) return { datePart: dateOnly[1], timePart: "" };
  const dt = new Date(text);
  if (Number.isNaN(dt.getTime())) return { datePart: text.slice(0, 10), timePart: "" };
  const y = dt.getFullYear();
  const m = String(dt.getMonth() + 1).padStart(2, "0");
  const d = String(dt.getDate()).padStart(2, "0");
  const hh = String(dt.getHours()).padStart(2, "0");
  const mi = String(dt.getMinutes()).padStart(2, "0");
  return { datePart: `${y}-${m}-${d}`, timePart: `${hh}:${mi}` };
}

export const ScheduleEventModal: React.FC<Props> = ({ item, onClose, onSaved }) => {
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState(UNCATEGORIZED_VALUE);
  const [customMode, setCustomMode] = useState(false);
  const [customCategory, setCustomCategory] = useState("");
  const [status, setStatus] = useState<"pending" | "done" | "cancelled">("pending");
  const [datePart, setDatePart] = useState("");
  const [startTime, setStartTime] = useState("");
  const [endTime, setEndTime] = useState("");
  const [description, setDescription] = useState("");
  const [saving, setSaving] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!item) return;
    setTitle(item.title);
    setCategory(normalizeCategoryForSelect(item.category));
    setCustomMode(false);
    setCustomCategory("");
    setStatus(item.status);
    const parsedStart = parseDateAndTime(item.start_at);
    const parsedEnd = parseDateAndTime(item.end_at);
    setDatePart(parsedStart.datePart);
    setStartTime(parsedStart.timePart);
    setEndTime(parsedEnd.timePart);
    setDescription(item.description || "");
    setConfirmDelete(false);
    setErrorMsg(null);
  }, [item]);

  useEffect(() => {
    if (!item) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [item, onClose]);

  if (!item || typeof document === "undefined") return null;

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) {
      setErrorMsg("請輸入行程標題。");
      return;
    }
    if (datePart && startTime && endTime && endTime < startTime) {
      setErrorMsg("結束時間不可早於開始時間。");
      return;
    }
    setSaving(true);
    setErrorMsg(null);
    try {
      const startIso = datePart
        ? startTime
          ? `${datePart}T${startTime}:00`
          : datePart
        : null;
      const endIso = datePart && endTime ? `${datePart}T${endTime}:00` : null;
      const resolvedCategory = customMode
        ? customCategory.trim() || UNCATEGORIZED_VALUE
        : category.trim() || UNCATEGORIZED_VALUE;

      await schedulerApi.updateItem(item.id, {
        title: title.trim(),
        category: resolvedCategory,
        status,
        start_at: startIso,
        end_at: endIso,
        description: description.trim(),
      });
      await onSaved();
      onClose();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    setSaving(true);
    setErrorMsg(null);
    try {
      await schedulerApi.deleteItem(item.id);
      await onSaved();
      onClose();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  };

  const inputCls =
    "w-full px-3 py-1.5 text-xs rounded-xl border border-[#DFD4C4] dark:border-[#3A342E] bg-[#F7F3EB]/85 dark:bg-[#2A2622]/90 text-[var(--wasat-text)] focus:outline-none focus:ring-2 focus:ring-[#D97757]/25 focus:border-[#D97757]/60";

  return createPortal(
    <div
      className="fixed inset-0 z-[60] bg-[#2C2621]/35 backdrop-blur-[2px] flex items-center justify-center p-4"
      onClick={onClose}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-md rounded-2xl bg-[#FFFDF9] dark:bg-[#211E1B] border border-[#E5DDD0] dark:border-[#342F2A] shadow-2xl overflow-hidden text-[var(--wasat-text)]"
      >
        <div className="px-5 py-3.5 border-b border-[var(--wasat-border)] flex items-center justify-between">
          <h3 className="text-sm font-extrabold flex items-center gap-2">
            <CalendarRange className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
            <span>編輯日程行程</span>
          </h3>
          <button type="button" onClick={onClose} className="p-1.5 rounded-lg text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]">
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSave} className="p-5 space-y-3">
          {errorMsg && (
            <div className="p-2.5 rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-rose-600 dark:text-rose-300 text-xs">
              {errorMsg}
            </div>
          )}

          <div>
            <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">行程標題</label>
            <input type="text" required value={title} onChange={(e) => setTitle(e.target.value)} className={inputCls} />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">分類</label>
              <WarmSelect
                size="sm"
                ariaLabel="行程分類"
                value={customMode ? CUSTOM_CATEGORY_SENTINEL : category}
                options={buildScheduleCategoryOptions(category)}
                onChange={(val) => {
                  if (val === CUSTOM_CATEGORY_SENTINEL) {
                    setCustomMode(true);
                    setCustomCategory("");
                  } else {
                    setCustomMode(false);
                    setCategory(val);
                  }
                }}
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">完成狀態</label>
              <WarmSelect
                size="sm"
                ariaLabel="完成狀態"
                value={status}
                options={STATUS_OPTIONS}
                onChange={(val) =>
                  setStatus(val === "done" || val === "cancelled" ? val : "pending")
                }
              />
            </div>
          </div>

          {customMode && (
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">自訂分類名稱</label>
              <input
                type="text"
                value={customCategory}
                onChange={(e) => setCustomCategory(e.target.value)}
                placeholder="輸入自訂分類（例如：留學準備）"
                className={inputCls}
                autoFocus
              />
            </div>
          )}

          <div>
            <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">行程日期</label>
            <WarmDatePicker value={datePart} onChange={setDatePart} allowClear placeholder="選擇日期" className="w-full" />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">開始時間 (HH:MM)</label>
              <input type="time" value={startTime} disabled={!datePart} onChange={(e) => setStartTime(e.target.value)} className={`${inputCls} font-mono disabled:opacity-45`} />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">結束時間 (HH:MM)</label>
              <input type="time" value={endTime} disabled={!datePart} onChange={(e) => setEndTime(e.target.value)} className={`${inputCls} font-mono disabled:opacity-45`} />
            </div>
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">備註說明（選填）</label>
            <textarea rows={2} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="地點、連結或補充事項…" className={`${inputCls} resize-none`} />
          </div>

          <div className="pt-2 border-t border-[var(--wasat-border)] flex items-center justify-between gap-2">
            {confirmDelete ? (
              <div className="flex items-center gap-1.5">
                <button type="button" disabled={saving} onClick={() => void handleDelete()} className="px-2.5 py-1.5 rounded-xl bg-[#C4554D] hover:bg-[#B04740] text-white text-[11px] font-bold">
                  確定刪除
                </button>
                <button type="button" onClick={() => setConfirmDelete(false)} className="px-2 py-1.5 rounded-xl border border-[var(--wasat-border)] text-[11px]">
                  取消
                </button>
              </div>
            ) : (
              <button type="button" disabled={saving} onClick={() => setConfirmDelete(true)} className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#C4554D] dark:text-[#E07A73] hover:opacity-80">
                <Trash2 className="w-3.5 h-3.5" />
                <span>刪除行程</span>
              </button>
            )}

            <div className="flex items-center gap-2">
              <button type="button" disabled={saving} onClick={onClose} className="px-3.5 py-1.5 rounded-xl border border-[var(--wasat-border)] text-xs font-bold text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]">
                取消
              </button>
              <button type="submit" disabled={saving} className="px-4 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white text-xs font-bold inline-flex items-center gap-1.5 shadow-sm disabled:opacity-50">
                <Save className="w-3.5 h-3.5" />
                <span>{saving ? "儲存中..." : "儲存修改"}</span>
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>,
    document.body
  );
};
