import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { CalendarClock, Save, Trash2, X } from "lucide-react";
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

const KIND_OPTIONS = [
  { value: "todo", label: "待辦 (todo)" },
  { value: "reminder", label: "提醒 (reminder)" },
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
  const timePart = hh === "00" && mi === "00" ? "" : `${hh}:${mi}`;
  return { datePart: `${y}-${m}-${d}`, timePart };
}

export const TodoEditModal: React.FC<Props> = ({ item, onClose, onSaved }) => {
  const [title, setTitle] = useState("");
  const [kind, setKind] = useState<"todo" | "reminder">("todo");
  const [datePart, setDatePart] = useState("");
  const [timePart, setTimePart] = useState("");
  const [category, setCategory] = useState(UNCATEGORIZED_VALUE);
  const [customCategoryMode, setCustomCategoryMode] = useState(false);
  const [customCategory, setCustomCategory] = useState("");
  const [description, setDescription] = useState("");
  const [saving, setSaving] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!item) return;
    setTitle(item.title);
    setKind(item.kind === "reminder" ? "reminder" : "todo");
    const parsed = parseDateAndTime(item.start_at ?? item.remind_at);
    setDatePart(parsed.datePart);
    setTimePart(parsed.timePart);
    setCategory(normalizeCategoryForSelect(item.category));
    setCustomCategoryMode(false);
    setCustomCategory("");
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

  if (!item) return null;

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) {
      setErrorMsg("請輸入標題。");
      return;
    }
    setSaving(true);
    setErrorMsg(null);
    try {
      const targetIso = datePart
        ? timePart
          ? `${datePart}T${timePart}:00`
          : datePart
        : null;
      const resolvedCategory = customCategoryMode
        ? customCategory.trim() || UNCATEGORIZED_VALUE
        : category.trim() || UNCATEGORIZED_VALUE;
      await schedulerApi.updateItem(item.id, {
        title: title.trim(),
        kind,
        category: resolvedCategory,
        description: description.trim(),
        start_at: targetIso,
        remind_at: kind === "reminder" ? targetIso : item.remind_at ? targetIso : null,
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
            <CalendarClock className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" />
            <span>編輯待辦／提醒</span>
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
            <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">標題</label>
            <input type="text" required value={title} onChange={(e) => setTitle(e.target.value)} className={inputCls} />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">類型</label>
              <WarmSelect
                size="sm"
                ariaLabel="項目類型"
                value={kind}
                options={KIND_OPTIONS}
                onChange={(val) => setKind(val === "reminder" ? "reminder" : "todo")}
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">分類標籤</label>
              <WarmSelect
                size="sm"
                ariaLabel="分類標籤"
                value={customCategoryMode ? CUSTOM_CATEGORY_SENTINEL : category}
                options={buildScheduleCategoryOptions(category)}
                onChange={(val) => {
                  if (val === CUSTOM_CATEGORY_SENTINEL) {
                    setCustomCategoryMode(true);
                    setCustomCategory("");
                  } else {
                    setCustomCategoryMode(false);
                    setCategory(val);
                  }
                }}
              />
            </div>
          </div>

          {customCategoryMode && (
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

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">目標日期（留空清除）</label>
              <WarmDatePicker value={datePart} onChange={setDatePart} allowClear placeholder="選擇日期" className="w-full" />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">時間（選填）</label>
              <input type="time" value={timePart} disabled={!datePart} onChange={(e) => setTimePart(e.target.value)} className={`${inputCls} font-mono disabled:opacity-45`} />
            </div>
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">備註說明（選填）</label>
            <textarea rows={3} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="補充細節或待辦備註…" className={`${inputCls} resize-none`} />
          </div>

          <div className="pt-2 border-t border-[var(--wasat-border)] flex items-center justify-between gap-2">
            {confirmDelete ? (
              <div className="flex items-center gap-1.5">
                <button type="button" disabled={saving} onClick={() => void handleDelete()} className="px-2.5 py-1.5 rounded-xl bg-rose-600 hover:bg-rose-500 text-white text-[11px] font-bold">
                  確定刪除
                </button>
                <button type="button" onClick={() => setConfirmDelete(false)} className="px-2 py-1.5 rounded-xl border border-[var(--wasat-border)] text-[11px]">
                  取消
                </button>
              </div>
            ) : (
              <button type="button" disabled={saving} onClick={() => setConfirmDelete(true)} className="inline-flex items-center gap-1 text-[11px] font-semibold text-rose-500/85 hover:text-rose-600">
                <Trash2 className="w-3.5 h-3.5" />
                <span>刪除項目</span>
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
