import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Monitor, Moon, Plus, RefreshCw, Save, Sparkles, XCircle } from "lucide-react";
import { presenceApi, type BreakType } from "@/api/presence";
import {
  proactiveApi,
  type ProactiveConfigResponse,
  type ProactiveRuleCreate,
  type ProactiveRuleResponse,
  type ProactiveRuleUpdate,
} from "@/api/proactive";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { BreakAdvancedSection } from "@/components/settings/BreakAdvancedSection";
import { formatRuleSchedule, ProactiveRuleModal } from "@/components/settings/ProactiveRuleModal";
import { fmtDuration, formatPresenceSource, usePresenceLiveStatus } from "@/hooks/usePresenceLiveStatus";

interface Props {
  embedded?: boolean;
}

export const ProactiveCompanionPanel: React.FC<Props> = ({ embedded = false }) => {
  const { presenceStatus, breakDraft, setBreakDraft, loadPresence, liveSitSec, liveMicroSec } =
    usePresenceLiveStatus();
  const [proactiveCfg, setProactiveCfg] = useState<ProactiveConfigResponse | null>(null);
  const [quietStart, setQuietStart] = useState("23:00");
  const [quietEnd, setQuietEnd] = useState("08:00");
  const [opportunisticCare, setOpportunisticCare] = useState(true);
  const [deskKeywords, setDeskKeywords] = useState("");
  const [rules, setRules] = useState<ProactiveRuleResponse[]>([]);
  const [modalRule, setModalRule] = useState<ProactiveRuleResponse | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [triggeringBreak, setTriggeringBreak] = useState<BreakType | null>(null);
  const [notice, setNotice] = useState<{ text: string; isErr: boolean } | null>(null);

  const loadProactive = useCallback(async () => {
    const [cfg, rList] = await Promise.all([
      proactiveApi.getConfig().catch(() => null),
      proactiveApi.listRules().catch(() => []),
    ]);
    if (cfg) {
      setProactiveCfg(cfg);
      setQuietStart(cfg.quiet_start);
      setQuietEnd(cfg.quiet_end);
      setOpportunisticCare(cfg.open_loop_opportunistic_care_enabled !== false);
      setDeskKeywords(cfg.desk_whitelist_keywords ?? "");
    }
    setRules(rList);
  }, []);

  useEffect(() => {
    void loadProactive();
  }, [loadProactive]);

  const handleSaveAll = async () => {
    if (!breakDraft || saving) return;
    setSaving(true);
    setNotice(null);
    try {
      const [updatedProactive, updatedBreak] = await Promise.all([
        proactiveApi.updateConfig({
          quiet_start: quietStart,
          quiet_end: quietEnd,
          open_loop_opportunistic_care_enabled: opportunisticCare,
          desk_whitelist_keywords: deskKeywords,
        }),
        presenceApi.updateConfig(breakDraft),
      ]);
      setProactiveCfg(updatedProactive);
      setBreakDraft(updatedBreak);
      await loadPresence(false);
      setNotice({ text: "已儲存主動陪伴與在席健康設定", isErr: false });
    } catch (err) {
      setNotice({ text: `儲存失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setSaving(false);
    }
  };

  const handleToggleRule = async (rule: ProactiveRuleResponse) => {
    const updated = await proactiveApi.updateRule(rule.id, { enabled: !rule.enabled });
    setRules((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
  };

  const handleCreateRule = async (payload: ProactiveRuleCreate) => {
    await proactiveApi.createRule(payload);
    await loadProactive();
  };

  const handleUpdateRule = async (id: number, payload: ProactiveRuleUpdate) => {
    await proactiveApi.updateRule(id, payload);
    await loadProactive();
  };

  const handleDeleteRule = async (id: number) => {
    await proactiveApi.deleteRule(id);
    await loadProactive();
  };

  const handleTriggerRule = async (rule: ProactiveRuleResponse) => {
    const res = await proactiveApi.triggerRule(rule.id, true);
    setNotice({
      text: res.status === "triggered" ? `已試跑「${rule.name}」：${res.content.slice(0, 36)}…` : `跳過執行：${res.reason}`,
      isErr: false,
    });
    await loadProactive();
  };

  const handleTriggerBreak = async (breakType: BreakType) => {
    setTriggeringBreak(breakType);
    setNotice(null);
    try {
      await presenceApi.triggerBreak(breakType);
      await loadPresence(false);
      setNotice({ text: `已觸發${breakType === "long" ? "長休息" : "微休息"}提醒`, isErr: false });
    } catch (err) {
      setNotice({ text: `試跑失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setTriggeringBreak(null);
    }
  };

  const breakMasterOn = Boolean(breakDraft && (breakDraft.break_engine_enabled || breakDraft.presence_host_enabled));

  const content = (
    <div className="space-y-3.5">
      <h2 className="text-sm font-extrabold flex items-center gap-2 text-[var(--wasat-text)]">
        <Sparkles className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
        <span>主動陪伴與在席健康</span>
      </h2>

      <div className="flex items-center justify-between gap-2 px-3 py-2 rounded-xl bg-[#4F8A6E]/10 dark:bg-[#6EB08F]/[0.12] border border-[#4F8A6E]/25 dark:border-[#6EB08F]/25 text-xs">
        <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 min-w-0">
          <span className="font-bold text-[#3D6E56] dark:text-[#86C4A4] shrink-0">{formatPresenceSource(presenceStatus)}</span>
          <span className="font-mono text-[11px] text-[var(--wasat-text)]">
            久坐 {fmtDuration(liveSitSec)} · 下次護眼 {fmtDuration(liveMicroSec)}
          </span>
          {presenceStatus?.paused_reason && (
            <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-[#EFEAE0] dark:bg-[#2E2925] text-[var(--wasat-text-muted)]">
              暫停：{presenceStatus.paused_reason}
            </span>
          )}
        </div>
        <button type="button" onClick={() => void loadPresence(false)} title="刷新在席狀態" aria-label="刷新在席狀態" className="p-1.5 rounded-lg text-[#4F8A6E] dark:text-[#6EB08F] hover:bg-[#4F8A6E]/15 transition-colors shrink-0">
          <RefreshCw className="w-3.5 h-3.5" />
        </button>
      </div>

      {proactiveCfg?.last_llm_error && (
        <div className="p-2.5 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-300/70 dark:border-amber-800 text-amber-800 dark:text-amber-200 text-xs flex items-start gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
          <div className="min-w-0 font-mono text-[11px] break-all">背景模型最近一次呼叫失敗：{proactiveCfg.last_llm_error}</div>
        </div>
      )}

      <div className="p-3.5 rounded-xl bg-[#FAF6F0] dark:bg-[#26221F] border border-[#E6DCCE] dark:border-[#3A342E] space-y-2.5 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <Moon className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D] shrink-0" />
          <span className="font-bold text-[var(--wasat-text)]">免打擾時段</span>
          <input type="time" value={quietStart} onChange={(e) => setQuietStart(e.target.value)} className="px-2 py-1 rounded-lg border border-[#DFD4C4] dark:border-[#3A342E] bg-[#FFFDF9] dark:bg-[#191614] font-mono text-[var(--wasat-text)]" />
          <span className="text-[var(--wasat-text-muted)]">至</span>
          <input type="time" value={quietEnd} onChange={(e) => setQuietEnd(e.target.value)} className="px-2 py-1 rounded-lg border border-[#DFD4C4] dark:border-[#3A342E] bg-[#FFFDF9] dark:bg-[#191614] font-mono text-[var(--wasat-text)]" />
        </div>
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2 pt-2 border-t border-dashed border-[#E6DCCE] dark:border-[#3A342E]">
          <label className="inline-flex items-center gap-2 font-bold text-[var(--wasat-text)] cursor-pointer select-none">
            <input type="checkbox" checked={breakMasterOn} disabled={!breakDraft} onChange={(e) => { const on = e.target.checked; setBreakDraft((prev) => (prev ? { ...prev, break_engine_enabled: on, presence_host_enabled: on } : prev)); }} className="w-4 h-4 rounded accent-[#D97757] dark:accent-[#E88D6D] cursor-pointer" />
            <span>20-20-20 護眼與在席偵測</span>
          </label>
          <label className="inline-flex items-center gap-2 font-bold text-[var(--wasat-text)] cursor-pointer select-none">
            <input type="checkbox" checked={opportunisticCare} onChange={(e) => setOpportunisticCare(e.target.checked)} className="w-4 h-4 rounded accent-[#D97757] dark:accent-[#E88D6D] cursor-pointer" />
            <span>空檔自然關心未完結事項</span>
          </label>
        </div>
      </div>

      <div className="space-y-2">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-bold text-[var(--wasat-text)]">定期陪伴規則</span>
          <button type="button" onClick={() => { setModalRule(null); setModalOpen(true); }} className="inline-flex items-center gap-1 px-2.5 py-1 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white text-xs font-bold shadow-sm transition-colors">
            <Plus className="w-3.5 h-3.5" />
            <span>新增陪伴規則</span>
          </button>
        </div>
        <div className="space-y-1.5">
          {rules.map((r) => (
            <div key={r.id} role="button" tabIndex={0} onClick={() => { setModalRule(r); setModalOpen(true); }} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setModalRule(r); setModalOpen(true); } }} className="flex items-center justify-between gap-3 rounded-xl border border-[#E6DCCE] dark:border-[#3A342E] bg-[#FAF6F0]/75 dark:bg-[#211E1B] px-3.5 py-2.5 cursor-pointer transition-colors hover:border-[#D97757]/45">
              <div className="flex items-center gap-2 min-w-0">
                <span className="text-xs font-bold text-[var(--wasat-text)] truncate">{r.name}</span>
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-[#EFEAE0] dark:bg-[#2E2925] text-[#8C6E58] dark:text-[#C5B4A3] font-mono shrink-0">{formatRuleSchedule(r)}</span>
                {r.desk_only && <span title="僅桌前空檔提醒" aria-label="僅桌前空檔提醒" className="text-[var(--wasat-text-muted)] shrink-0"><Monitor className="w-3 h-3" /></span>}
              </div>
              <input type="checkbox" checked={r.enabled} aria-label={`啟用規則 ${r.name}`} onClick={(e) => e.stopPropagation()} onChange={() => void handleToggleRule(r)} className="w-4 h-4 rounded accent-[#D97757] dark:accent-[#E88D6D] cursor-pointer shrink-0" />
            </div>
          ))}
        </div>
      </div>

      {breakDraft && (
        <BreakAdvancedSection draft={breakDraft} deskKeywords={deskKeywords} triggeringBreak={triggeringBreak} onBreakChange={(patch) => setBreakDraft((prev) => (prev ? { ...prev, ...patch } : prev))} onDeskKeywordsChange={setDeskKeywords} onTriggerBreak={handleTriggerBreak} />
      )}

      {notice && (
        <div className={`px-3 py-2 rounded-xl text-xs font-semibold flex items-center gap-2 ${notice.isErr ? "bg-rose-50 dark:bg-rose-950/40 text-rose-600 dark:text-rose-300 border border-rose-200 dark:border-rose-800" : "bg-[#4F8A6E]/[0.12] text-[#4F8A6E] dark:text-[#6EB08F] border border-[#4F8A6E]/30"}`}>
          {notice.isErr ? <XCircle className="w-4 h-4 shrink-0" /> : <CheckCircle2 className="w-4 h-4 shrink-0" />}
          <span className="truncate">{notice.text}</span>
        </div>
      )}

      <div className="flex justify-end pt-0.5">
        <button type="button" disabled={saving || !breakDraft} onClick={() => void handleSaveAll()} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white text-xs font-bold shadow-sm disabled:opacity-50 transition-colors">
          <Save className="w-3.5 h-3.5" />
          <span>{saving ? "儲存中..." : "儲存設定"}</span>
        </button>
      </div>

      <ProactiveRuleModal open={modalOpen} rule={modalRule} onClose={() => setModalOpen(false)} onCreate={handleCreateRule} onUpdate={handleUpdateRule} onDelete={handleDeleteRule} onTrigger={handleTriggerRule} />
    </div>
  );

  return embedded ? content : <WarmInteractiveCard glowTone="terracotta" padding="md">{content}</WarmInteractiveCard>;
};
