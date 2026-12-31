import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Check, Trash2, X } from "lucide-react";
import type { OpenLoopCategory, OpenLoopCreatePayload, OpenLoopItem } from "@/api/livingCompanion";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";

export const OPEN_LOOP_CATEGORY_LABELS: Record<OpenLoopCategory, string> = {
  work_study: "工作學業",
  health: "健康",
  relationship: "人際",
  decision: "待決定",
  life: "生活",
};

const CATEGORY_OPTIONS: WarmSelectOption[] = (
  Object.entries(OPEN_LOOP_CATEGORY_LABELS) as [OpenLoopCategory, string][]
).map(([value, label]) => ({ value, label }));

const DELAY_OPTIONS: WarmSelectOption[] = [
  { value: "1", label: "盡快（1 小時後）" },
  { value: "12", label: "12 小時後" },
  { value: "24", label: "24 小時後（預設）" },
  { value: "48", label: "48 小時後" },
  { value: "72", label: "3 天後" },
];

interface Props {
  open: boolean;
  item: OpenLoopItem | null;
  onClose: () => void;
  onCreate: (payload: OpenLoopCreatePayload) => Promise<void>;
  onResolve: (id: number) => Promise<void>;
  onDelete: (id: number) => Promise<void>;
}

export const OpenLoopModal: React.FC<Props> = ({ open, item, onClose, onCreate, onResolve, onDelete }) => {
  const [title, setTitle] = useState("");
  const [note, setNote] = useState("");
  const [category, setCategory] = useState<OpenLoopCategory>("life");
  const [delayHours, setDelayHours] = useState("24");
  const [busy, setBusy] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setTitle(""); setNote(""); setCategory("life"); setDelayHours("24");
    setConfirmDelete(false); setErrMsg(null);
  }, [open, item]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open || typeof document === "undefined") return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || busy) return;
    setBusy(true); setErrMsg(null);
    try {
      await onCreate({ title: title.trim(), context_note: note.trim(), category, follow_up_after_hours: Number(delayHours) || 24 });
      onClose();
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "新增失敗");
    } finally { setBusy(false); }
  };

  const handleResolve = async () => {
    if (!item || busy) return;
    setBusy(true);
    try { await onResolve(item.id); onClose(); } finally { setBusy(false); }
  };

  const handleDelete = async () => {
    if (!item || busy) return;
    if (!confirmDelete) { setConfirmDelete(true); return; }
    setBusy(true);
    try { await onDelete(item.id); onClose(); } finally { setBusy(false); }
  };

  const inputCls = "w-full px-3 py-2 rounded-xl border border-[#DFD4C4] dark:border-[#3A342E] bg-[#FAF6F0] dark:bg-[#191614] text-xs text-[var(--wasat-text)] focus:outline-none focus:border-[#D97757] dark:focus:border-[#E88D6D]";

  return createPortal(
    <div className="fixed inset-0 z-[65] flex items-center justify-center p-4 bg-[#151311]/55 backdrop-blur-sm" onClick={onClose}>
      <div className="w-full max-w-md rounded-2xl bg-[#FFFDF9] dark:bg-[#211E1B] border border-[#DFD4C4] dark:border-[#3A342E] shadow-2xl overflow-hidden" onClick={(e) => e.stopPropagation()}>
        <div className="px-5 py-3.5 border-b border-dashed border-[var(--wasat-border)] flex items-center justify-between bg-[#FAF6F0]/80 dark:bg-[#1C1917]">
          <h3 className="text-sm font-bold text-[var(--wasat-text)]">{item ? "🫧 惦記事項詳情" : "🫧 新增惦記事項"}</h3>
          <button type="button" onClick={onClose} className="p-1.5 rounded-lg text-[var(--wasat-text-muted)] hover:bg-[var(--wasat-surface-muted)]"><X className="w-4 h-4" /></button>
        </div>

        {item ? (
          <div className="p-5 space-y-3 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="text-sm font-bold text-[var(--wasat-text)]">{item.title}</span>
              <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#D97757]/[0.12] text-[#D97757] dark:text-[#E88D6D] shrink-0">
                {OPEN_LOOP_CATEGORY_LABELS[item.category] ?? "生活"}
              </span>
            </div>
            <p className="text-[12px] text-[var(--wasat-text-muted)] whitespace-pre-wrap leading-relaxed bg-[#FAF6F0] dark:bg-[#191614] p-3 rounded-xl border border-[#EAE1D3] dark:border-[#342F2A]">
              {item.context_note || "（無額外背景說明）"}
            </p>
            <div className="flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-[var(--wasat-text-muted)]">
              <span>建立於：{item.created_at.slice(0, 10)}</span>
              <span>進度：{item.follow_up_count > 0 ? `已關心 ${item.follow_up_count}/2 次` : "尚待空檔關心"}</span>
              {item.origin_persona_name && <span>來源：{item.origin_persona_name}</span>}
            </div>
            <div className="pt-3 border-t border-dashed border-[var(--wasat-border)] flex items-center justify-between gap-2">
              <button type="button" onClick={handleDelete} disabled={busy} className="px-3 py-1.5 rounded-xl text-xs font-semibold text-[#B84A39] dark:text-[#E07A6B] hover:bg-[#B84A39]/10 flex items-center gap-1">
                <Trash2 className="w-3.5 h-3.5" />
                <span>{confirmDelete ? "再次點擊確認刪除" : "刪除"}</span>
              </button>
              <div className="flex items-center gap-2">
                <button type="button" onClick={onClose} className="px-3.5 py-1.5 rounded-xl border border-[var(--wasat-border)] text-xs font-semibold text-[var(--wasat-text-muted)]">取消</button>
                <button type="button" onClick={handleResolve} disabled={busy} className="px-4 py-1.5 rounded-xl bg-[#4F8A6E] hover:bg-[#41755C] dark:bg-[#6EB08F] dark:text-[#151311] text-white text-xs font-bold flex items-center gap-1">
                  <Check className="w-3.5 h-3.5" />
                  <span>標記已完結</span>
                </button>
              </div>
            </div>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="p-5 space-y-3.5 text-xs">
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">標題（最多 60 字）</label>
              <input type="text" maxLength={60} required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="例：週四下午視訊面試、皮膚科回診" className={inputCls} />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">背景說明（選填，最多 180 字）</label>
              <textarea rows={3} maxLength={180} value={note} onChange={(e) => setNote(e.target.value)} placeholder="留一句簡短脈絡，方便夥伴自然關心" className={inputCls} />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">分類</label>
                <WarmSelect value={category} options={CATEGORY_OPTIONS} onChange={(v) => setCategory(v as OpenLoopCategory)} />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">適合關心時機</label>
                <WarmSelect value={delayHours} options={DELAY_OPTIONS} onChange={setDelayHours} />
              </div>
            </div>
            {errMsg && <p className="text-[11px] text-[#B84A39] dark:text-[#E07A6B]">{errMsg}</p>}
            <div className="pt-2 border-t border-dashed border-[var(--wasat-border)] flex justify-end gap-2">
              <button type="button" onClick={onClose} className="px-3.5 py-1.5 rounded-xl border border-[var(--wasat-border)] text-xs font-semibold text-[var(--wasat-text-muted)]">取消</button>
              <button type="submit" disabled={busy || !title.trim()} className="px-4 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white text-xs font-bold disabled:opacity-50">
                {busy ? "儲存中..." : "新增惦記"}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>,
    document.body
  );
};
