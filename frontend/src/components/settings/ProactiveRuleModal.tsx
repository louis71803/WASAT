import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Trash2, X, Zap } from "lucide-react";
import type { ProactiveRuleCreate, ProactiveRuleResponse, ProactiveRuleUpdate } from "@/api/proactive";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";

const RULE_TYPE_OPTIONS: WarmSelectOption[] = [
  { value: "checkin", label: "近況關懷" }, { value: "hydration", label: "喝水伸展" },
  { value: "finance_review", label: "睡前記帳回顧" }, { value: "weekly_review", label: "每週生活回顧" },
  { value: "monthly_review", label: "每月總結回顧" }, { value: "habit_nudge", label: "習慣打卡提醒" },
  { value: "custom", label: "自訂陪伴" },
];

const TRIGGER_OPTIONS: WarmSelectOption[] = [
  { value: "daily", label: "每日固定時間" }, { value: "weekly", label: "每週固定星期" },
  { value: "monthly", label: "每月固定日期" }, { value: "interval", label: "固定間隔分鐘" },
];

export const DOW_OPTIONS: WarmSelectOption[] = [
  { value: "mon", label: "週一" }, { value: "tue", label: "週二" }, { value: "wed", label: "週三" },
  { value: "thu", label: "週四" }, { value: "fri", label: "週五" }, { value: "sat", label: "週六" },
  { value: "sun", label: "週日" },
];

export function formatRuleSchedule(rule: ProactiveRuleResponse): string {
  if (rule.trigger_type === "interval") return `每 ${rule.interval_minutes ?? 60} 分鐘`;
  if (rule.trigger_type === "daily") return `每日 ${rule.time_of_day ?? "15:00"}`;
  if (rule.trigger_type === "weekly") {
    const dow = DOW_OPTIONS.find((d) => d.value === rule.day_of_week)?.label ?? rule.day_of_week ?? "週日";
    return `每${dow} ${rule.time_of_day ?? "20:30"}`;
  }
  if (rule.trigger_type === "monthly") return `每月 ${rule.day_of_month ?? 1} 日 ${rule.time_of_day ?? "20:00"}`;
  return rule.cron_expr ? `Cron ${rule.cron_expr}` : "自訂排程";
}

function formatLastTriggered(ts: string | null): string {
  if (!ts) return "尚未觸發";
  const d = new Date(ts);
  if (Number.isNaN(d.getTime())) return ts.slice(0, 16).replace("T", " ");
  return d.toLocaleString("zh-TW", { year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false });
}

interface Props {
  open: boolean; rule: ProactiveRuleResponse | null; onClose: () => void;
  onCreate: (payload: ProactiveRuleCreate) => Promise<void>;
  onUpdate: (id: number, payload: ProactiveRuleUpdate) => Promise<void>;
  onDelete: (id: number) => Promise<void>;
  onTrigger?: (rule: ProactiveRuleResponse) => Promise<void>;
}

export const ProactiveRuleModal: React.FC<Props> = ({ open, rule, onClose, onCreate, onUpdate, onDelete, onTrigger }) => {
  const [name, setName] = useState("");
  const [ruleType, setRuleType] = useState("checkin");
  const [triggerType, setTriggerType] = useState("daily");
  const [intervalMinutes, setIntervalMinutes] = useState(60);
  const [timeOfDay, setTimeOfDay] = useState("15:00");
  const [dayOfWeek, setDayOfWeek] = useState("sun");
  const [dayOfMonth, setDayOfMonth] = useState(1);
  const [promptHint, setPromptHint] = useState("");
  const [deskOnly, setDeskOnly] = useState(false);
  const [busy, setBusy] = useState(false);
  const [triggering, setTriggering] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setName(rule?.name ?? ""); setRuleType(rule?.rule_type || "checkin");
    setTriggerType(rule?.trigger_type && rule.trigger_type !== "cron" ? rule.trigger_type : "daily");
    setIntervalMinutes(rule?.interval_minutes ?? 60); setTimeOfDay(rule?.time_of_day || "15:00");
    setDayOfWeek(rule?.day_of_week || "sun"); setDayOfMonth(rule?.day_of_month ?? 1);
    setPromptHint(rule?.prompt_hint || ""); setDeskOnly(Boolean(rule?.desk_only));
    setConfirmDelete(false); setErrMsg(null);
  }, [open, rule]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open || typeof document === "undefined") return null;

  const isEdit = Boolean(rule);
  const inputCls = "w-full px-3 py-2 rounded-xl border border-[#DFD4C4] dark:border-[#3A342E] bg-[#FAF6F0] dark:bg-[#191614] text-xs text-[var(--wasat-text)] focus:outline-none focus:border-[#D97757] dark:focus:border-[#E88D6D]";

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || busy) return;
    setBusy(true);
    setErrMsg(null);
    const payload: ProactiveRuleUpdate = {
      name: name.trim(), rule_type: ruleType, trigger_type: triggerType,
      interval_minutes: triggerType === "interval" ? intervalMinutes : null,
      time_of_day: triggerType !== "interval" ? timeOfDay : null,
      day_of_week: triggerType === "weekly" ? dayOfWeek : null,
      day_of_month: triggerType === "monthly" ? dayOfMonth : null,
      prompt_hint: promptHint.trim(), desk_only: deskOnly,
    };
    try {
      if (rule) await onUpdate(rule.id, payload);
      else await onCreate({ ...payload, name: name.trim(), enabled: true });
      onClose();
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "儲存規則失敗");
    } finally { setBusy(false); }
  };

  const handleDelete = async () => {
    if (!rule || busy) return;
    if (!confirmDelete) { setConfirmDelete(true); return; }
    setBusy(true);
    try { await onDelete(rule.id); onClose(); } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "刪除規則失敗");
    } finally { setBusy(false); }
  };

  const handleTrigger = async () => {
    if (!rule || !onTrigger || triggering) return;
    setTriggering(true);
    setErrMsg(null);
    try { await onTrigger(rule); } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "測試觸發失敗");
    } finally { setTriggering(false); }
  };

  return createPortal(
    <div className="fixed inset-0 z-[60] flex items-center justify-center p-4 bg-[#151311]/55 backdrop-blur-sm" onClick={onClose}>
      <div className="w-full max-w-md rounded-2xl bg-[#FFFDF9] dark:bg-[#211E1B] border border-[#DFD4C4] dark:border-[#3A342E] shadow-2xl overflow-hidden" onClick={(e) => e.stopPropagation()}>
        <div className="px-5 py-3.5 border-b border-dashed border-[var(--wasat-border)] flex items-center justify-between bg-[#FAF6F0]/85 dark:bg-[#1C1917]">
          <h3 className="text-sm font-bold text-[var(--wasat-text)]">{isEdit ? "編輯陪伴規則" : "新增陪伴規則"}</h3>
          <button type="button" onClick={onClose} aria-label="關閉彈窗" className="p-1.5 rounded-lg text-[var(--wasat-text-muted)] hover:bg-[var(--wasat-surface-muted)]"><X className="w-4 h-4" /></button>
        </div>
        <form onSubmit={handleSubmit} className="p-5 space-y-3.5 text-xs">
          <div>
            <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">規則名稱</label>
            <input type="text" required value={name} onChange={(e) => setName(e.target.value)} placeholder="例：每週生活與習慣回顧" className={inputCls} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">規則類型</label>
              <WarmSelect ariaLabel="規則類型" value={ruleType} options={RULE_TYPE_OPTIONS} onChange={(v) => { setRuleType(v); if (!isEdit && v === "hydration") setDeskOnly(true); }} />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">觸發排程</label>
              <WarmSelect ariaLabel="觸發排程" value={triggerType} options={TRIGGER_OPTIONS} onChange={setTriggerType} />
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            {triggerType === "interval" ? (
              <label className="flex items-center gap-2 text-[11px] font-semibold text-[var(--wasat-text-muted)]">
                <span>每隔</span>
                <input type="number" min={5} max={1440} value={intervalMinutes} onChange={(e) => setIntervalMinutes(Number(e.target.value) || 60)} className="w-20 px-2.5 py-1.5 rounded-xl border border-[#DFD4C4] dark:border-[#3A342E] bg-[#FAF6F0] dark:bg-[#191614] font-mono text-xs text-[var(--wasat-text)]" />
                <span>分鐘觸發</span>
              </label>
            ) : (
              <>
                {triggerType === "weekly" && <WarmSelect ariaLabel="星期幾" value={dayOfWeek} options={DOW_OPTIONS} onChange={setDayOfWeek} className="w-28 shrink-0" />}
                {triggerType === "monthly" && (
                  <label className="flex items-center gap-1.5 text-[11px] font-semibold text-[var(--wasat-text-muted)]">
                    <span>每月第</span>
                    <input type="number" min={1} max={28} value={dayOfMonth} onChange={(e) => setDayOfMonth(Number(e.target.value) || 1)} className="w-16 px-2 py-1.5 rounded-xl border border-[#DFD4C4] dark:border-[#3A342E] bg-[#FAF6F0] dark:bg-[#191614] font-mono text-xs text-[var(--wasat-text)]" />
                    <span>日</span>
                  </label>
                )}
                <input type="time" value={timeOfDay} onChange={(e) => setTimeOfDay(e.target.value)} className="px-2.5 py-1.5 rounded-xl border border-[#DFD4C4] dark:border-[#3A342E] bg-[#FAF6F0] dark:bg-[#191614] font-mono text-xs text-[var(--wasat-text)]" />
              </>
            )}
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">陪伴引導說明</label>
            <textarea rows={3} value={promptHint} onChange={(e) => setPromptHint(e.target.value)} placeholder="簡述夥伴在這個時段應關心的內容或語氣（選填）" className={inputCls} />
          </div>
          <label className="flex items-center gap-2 text-xs text-[var(--wasat-text)] cursor-pointer select-none">
            <input type="checkbox" checked={deskOnly} onChange={(e) => setDeskOnly(e.target.checked)} className="w-4 h-4 rounded accent-[#D97757] dark:accent-[#E88D6D] cursor-pointer" />
            <span>僅桌前空檔提醒（忙碌行程或番茄鐘進行中自動靜默）</span>
          </label>
          {rule && (
            <div className="flex items-center justify-between gap-2 pt-1 text-[11px] text-[var(--wasat-text-muted)]">
              <span className="truncate">上次觸發：{formatLastTriggered(rule.last_triggered_at)}</span>
              {onTrigger && (
                <button type="button" disabled={triggering} onClick={() => void handleTrigger()} className="shrink-0 inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-[#DFD4C4] dark:border-[#3A342E] bg-[#FAF6F0] dark:bg-[#26221F] hover:border-[#D97757]/50 text-[var(--wasat-text)] font-semibold transition-colors disabled:opacity-50">
                  <Zap className="w-3 h-3 text-[#D97757] dark:text-[#E88D6D]" />
                  <span>{triggering ? "觸發中..." : "立即測試觸發"}</span>
                </button>
              )}
            </div>
          )}
          {errMsg && <p className="text-[11px] text-[#B84A39] dark:text-[#E07A6B]">{errMsg}</p>}
          <div className="pt-3 border-t border-dashed border-[var(--wasat-border)] flex items-center justify-between gap-2">
            {rule ? (
              <button type="button" disabled={busy} onClick={() => void handleDelete()} className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-xs font-semibold text-[#B84A39] dark:text-[#E07A6B] hover:bg-[#B84A39]/10 transition-colors">
                <Trash2 className="w-3.5 h-3.5" />
                <span>{confirmDelete ? "確定刪除？" : "刪除規則"}</span>
              </button>
            ) : <span />}
            <div className="flex items-center gap-2">
              <button type="button" onClick={onClose} className="px-3.5 py-1.5 rounded-xl border border-[var(--wasat-border)] text-xs font-semibold text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]">取消</button>
              <button type="submit" disabled={busy || !name.trim()} className="px-4 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white text-xs font-bold disabled:opacity-50 transition-colors">
                {busy ? "儲存中..." : isEdit ? "儲存規則" : "新增規則"}
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>,
    document.body
  );
};
