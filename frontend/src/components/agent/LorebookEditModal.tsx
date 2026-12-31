import React, { useEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import { Save, Trash2, X } from "lucide-react";
import type { LoreCreatePayload, LoreEntryItem, LoreTimeSlot, LoreUpdatePayload } from "@/api/livingCompanion";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";

export const LORE_TIME_SLOT_LABELS: Record<LoreTimeSlot, string> = {
  "": "不限時段",
  morning: "🌅 早晨 (06–11)",
  afternoon: "☀️ 午後 (12–17)",
  evening: "🌆 傍晚 (18–22)",
  late_night: "🌙 深夜 (23–05)",
};

const TIME_SLOT_OPTIONS: WarmSelectOption[] = (
  Object.entries(LORE_TIME_SLOT_LABELS) as [LoreTimeSlot, string][]
).map(([value, label]) => ({ value, label }));

const PRIORITY_OPTIONS: WarmSelectOption[] = [
  { value: "10", label: "最高 (10)" },
  { value: "8", label: "較高 (8)" },
  { value: "5", label: "一般 (5)" },
  { value: "3", label: "較低 (3)" },
];

function parseTriggerInput(raw: string): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const part of raw.split(/[,，、\s]+/)) {
    const clean = part.trim().slice(0, 30);
    if (clean && !seen.has(clean.toLowerCase())) { seen.add(clean.toLowerCase()); out.push(clean); }
    if (out.length >= 12) break;
  }
  return out;
}

interface Props {
  open: boolean;
  entry: LoreEntryItem | null;
  personaId: number;
  personaName: string;
  onClose: () => void;
  onCreate: (payload: LoreCreatePayload) => Promise<void>;
  onUpdate: (id: number, payload: LoreUpdatePayload) => Promise<void>;
  onDelete: (id: number) => Promise<void>;
}

export const LorebookEditModal: React.FC<Props> = ({
  open, entry, personaId, personaName, onClose, onCreate, onUpdate, onDelete,
}) => {
  const [title, setTitle] = useState("");
  const [scope, setScope] = useState<"persona" | "shared">("persona");
  const [triggersRaw, setTriggersRaw] = useState("");
  const [timeSlot, setTimeSlot] = useState<LoreTimeSlot>("");
  const [priority, setPriority] = useState("5");
  const [content, setContent] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setTitle(entry?.title ?? "");
    setScope(entry ? (entry.persona_id === null ? "shared" : "persona") : "persona");
    setTriggersRaw(entry ? entry.triggers.join("、") : "");
    setTimeSlot(entry?.time_slot ?? "");
    setPriority(String(entry ? (entry.priority >= 9 ? 10 : entry.priority >= 7 ? 8 : entry.priority <= 3 ? 3 : 5) : 5));
    setContent(entry?.content ?? "");
    setConfirmDelete(false); setErrMsg(null);
  }, [open, entry]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  const parsedTriggers = useMemo(() => parseTriggerInput(triggersRaw), [triggersRaw]);
  const scopeOptions: WarmSelectOption[] = useMemo(() => [
    { value: "persona", label: `僅限「${personaName || "此夥伴"}」專屬` },
    { value: "shared", label: "全夥伴共用世界觀" },
  ], [personaName]);

  if (!open || typeof document === "undefined") return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !content.trim() || busy) return;
    setBusy(true); setErrMsg(null);
    const payload = {
      persona_id: scope === "shared" ? null : personaId,
      title: title.trim(), triggers: parsedTriggers, time_slot: timeSlot,
      priority: Number(priority) || 5, content: content.trim(),
    };
    try {
      if (entry) await onUpdate(entry.id, payload);
      else await onCreate({ ...payload, enabled: true });
      onClose();
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "儲存失敗");
    } finally { setBusy(false); }
  };

  const handleDelete = async () => {
    if (!entry || busy) return;
    if (!confirmDelete) { setConfirmDelete(true); return; }
    setBusy(true);
    try { await onDelete(entry.id); onClose(); } finally { setBusy(false); }
  };

  const inputCls = "w-full px-3 py-2 rounded-xl border border-[#DFD4C4] dark:border-[#3A342E] bg-[#FAF6F0] dark:bg-[#191614] text-xs text-[var(--wasat-text)] focus:outline-none focus:border-[#D97757] dark:focus:border-[#E88D6D]";

  return createPortal(
    <div className="fixed inset-0 z-[75] flex items-center justify-center p-4 bg-[#151311]/55 backdrop-blur-sm" onClick={onClose}>
      <div className="w-full max-w-lg rounded-2xl bg-[#FFFDF9] dark:bg-[#211E1B] border border-[#DFD4C4] dark:border-[#3A342E] shadow-2xl overflow-hidden" onClick={(e) => e.stopPropagation()}>
        <div className="px-5 py-3.5 border-b border-dashed border-[var(--wasat-border)] flex items-center justify-between bg-[#FAF6F0]/80 dark:bg-[#1C1917]">
          <h3 className="text-sm font-bold text-[var(--wasat-text)]">{entry ? "📖 編輯世界觀與情境彩蛋" : "📖 新增世界觀與情境彩蛋"}</h3>
          <button type="button" onClick={onClose} className="p-1.5 rounded-lg text-[var(--wasat-text-muted)] hover:bg-[var(--wasat-surface-muted)]"><X className="w-4 h-4" /></button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-3.5 text-xs">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">標題（最多 40 字）</label>
              <input type="text" maxLength={40} required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="例：隱藏拉麵與甜點雷達" className={inputCls} />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">適用範圍</label>
              <WarmSelect value={scope} options={scopeOptions} onChange={(v) => setScope(v as "persona" | "shared")} />
            </div>
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">觸發關鍵字（逗號、頓號或空白分隔；留空搭配時段即為純時段彩蛋）</label>
            <input type="text" value={triggersRaw} onChange={(e) => setTriggersRaw(e.target.value)} placeholder="例：拉麵、甜點、宵夜" className={inputCls} />
            {parsedTriggers.length > 0 && (
              <div className="flex flex-wrap gap-1 mt-1.5">
                {parsedTriggers.map((kw) => (
                  <span key={kw} className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#D97757]/[0.12] text-[#D97757] dark:text-[#E88D6D]">#{kw}</span>
                ))}
              </div>
            )}
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">觸發時段</label>
              <WarmSelect value={timeSlot} options={TIME_SLOT_OPTIONS} onChange={(v) => setTimeSlot(v as LoreTimeSlot)} />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">優先順序</label>
              <WarmSelect value={priority} options={PRIORITY_OPTIONS} onChange={setPriority} />
            </div>
          </div>

          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">世界觀／彩蛋內容</label>
              <span className="text-[10px] font-mono text-[var(--wasat-text-muted)]">{content.length} / 120</span>
            </div>
            <textarea rows={3} maxLength={120} required value={content} onChange={(e) => setContent(e.target.value)} placeholder="精簡描述命中後想讓夥伴自然帶出的設定或反應" className={inputCls} />
          </div>

          {errMsg && <p className="text-[11px] text-[#B84A39] dark:text-[#E07A6B]">{errMsg}</p>}

          <div className="pt-3 border-t border-dashed border-[var(--wasat-border)] flex items-center justify-between gap-2">
            <div>
              {entry && (
                <button type="button" onClick={handleDelete} disabled={busy} className="px-3 py-1.5 rounded-xl text-xs font-semibold text-[#B84A39] dark:text-[#E07A6B] hover:bg-[#B84A39]/10 flex items-center gap-1">
                  <Trash2 className="w-3.5 h-3.5" />
                  <span>{confirmDelete ? "再次點擊確認刪除" : "刪除"}</span>
                </button>
              )}
            </div>
            <div className="flex items-center gap-2">
              <button type="button" onClick={onClose} className="px-3.5 py-1.5 rounded-xl border border-[var(--wasat-border)] text-xs font-semibold text-[var(--wasat-text-muted)]">取消</button>
              <button type="submit" disabled={busy || !title.trim() || !content.trim()} className="px-4 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white text-xs font-bold flex items-center gap-1 disabled:opacity-50">
                <Save className="w-3.5 h-3.5" />
                <span>{busy ? "儲存中..." : "儲存彩蛋"}</span>
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>,
    document.body
  );
};
