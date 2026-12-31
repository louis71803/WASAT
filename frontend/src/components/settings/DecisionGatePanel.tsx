import React, { useCallback, useEffect, useState } from "react";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import {
  decisionApi,
  type DecisionApiProtocol,
  type DecisionConfigResponse,
  type DecisionTraceItem,
} from "@/api/decision";
import { CheckCircle2, ChevronDown, ChevronRight, GitBranch, RotateCw, Save, XCircle } from "lucide-react";

interface Props {
  refreshKey?: number;
  embedded?: boolean;
}

type GateKey =
  | "turn_router_enabled"
  | "forget_gate_enabled"
  | "schedule_guard_enabled"
  | "avatar_director_enabled";

const GATE_LABELS: Record<DecisionTraceItem["gate"], string> = {
  turn_router: "智慧分流",
  forget_gate: "遺忘安全鎖",
  schedule_guard: "行程靜默",
  avatar_director: "表情導演",
};

const PROTOCOL_OPTIONS: ReadonlyArray<{ value: DecisionApiProtocol; label: string; title: string }> = [
  { value: "auto", label: "自動偵測", title: "依模型名稱自動選擇最佳協議" },
  { value: "systemone", label: "System One", title: "適用 System One 專用高速分類模型" },
  { value: "chat_json", label: "Chat JSON", title: "適用一般輕量聊天模型" },
];

const GATE_ITEMS: ReadonlyArray<{ key: GateKey; label: string }> = [
  { key: "turn_router_enabled", label: "對話工具分流與自動讀空氣" },
  { key: "forget_gate_enabled", label: "安全遺忘雙重確認鎖" },
  { key: "schedule_guard_enabled", label: "未知行程自動靜默判斷" },
  { key: "avatar_director_enabled", label: "夥伴 2.5D 表情與動作導演" },
];

export const DecisionGatePanel: React.FC<Props> = ({ refreshKey = 0, embedded = false }) => {
  const [config, setConfig] = useState<DecisionConfigResponse | null>(null);
  const [apiProtocol, setApiProtocol] = useState<DecisionApiProtocol>("auto");
  const [gatesDraft, setGatesDraft] = useState<Record<GateKey, boolean>>({
    turn_router_enabled: true,
    forget_gate_enabled: true,
    schedule_guard_enabled: true,
    avatar_director_enabled: true,
  });
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<{ text: string; isErr: boolean } | null>(null);
  const [showTraces, setShowTraces] = useState(false);
  const [traces, setTraces] = useState<DecisionTraceItem[]>([]);
  const [loadingTraces, setLoadingTraces] = useState(false);

  const syncFromConfig = (res: DecisionConfigResponse) => {
    setConfig(res);
    setApiProtocol(res.api_protocol);
    setGatesDraft({
      turn_router_enabled: res.turn_router_enabled,
      forget_gate_enabled: res.forget_gate_enabled,
      schedule_guard_enabled: res.schedule_guard_enabled,
      avatar_director_enabled: res.avatar_director_enabled,
    });
  };

  const loadConfig = useCallback(async () => {
    const res = await decisionApi.getConfig().catch(() => null);
    if (res) syncFromConfig(res);
  }, []);

  const loadTraces = useCallback(async () => {
    setLoadingTraces(true);
    setTraces(await decisionApi.getRecentTraces().catch(() => []));
    setLoadingTraces(false);
  }, []);

  useEffect(() => {
    void loadConfig();
  }, [loadConfig, refreshKey]);

  useEffect(() => {
    if (showTraces) void loadTraces();
  }, [showTraces, loadTraces]);

  const handleSave = async () => {
    setSaving(true);
    setFeedback(null);
    try {
      const updated = await decisionApi.updateConfig({ api_protocol: apiProtocol, ...gatesDraft });
      syncFromConfig(updated);
      setFeedback({ text: "智慧分流設定已儲存！", isErr: false });
    } catch (err: unknown) {
      setFeedback({ text: `儲存失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setSaving(false);
    }
  };

  if (!config) return null;

  const effectiveProtocolLabel = config.effective_protocol === "systemone" ? "System One" : "Chat JSON";

  const content = (
    <div className="space-y-3 text-xs">
      {!embedded && (
        <h2 className="text-sm font-extrabold flex items-center gap-2 text-[var(--wasat-text)]">
          <GitBranch className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
          <span>智慧分流與安全確認</span>
        </h2>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 rounded-xl bg-[#FAF6F0] dark:bg-[#26221F] border border-[#E6DCCE] dark:border-[#3A342E]">
        <div className="flex flex-wrap items-center gap-1.5">
          {PROTOCOL_OPTIONS.map((opt) => {
            const active = apiProtocol === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                title={opt.title}
                onClick={() => setApiProtocol(opt.value)}
                className={`px-2.5 py-1 rounded-full text-[11px] font-bold border transition-colors ${
                  active
                    ? "bg-[#D97757] dark:bg-[#E88D6D] text-white border-[#D97757] dark:border-[#E88D6D] shadow-sm"
                    : "bg-[#FFFDF9] dark:bg-[#191614] text-[var(--wasat-text-muted)] border-[#DFD4C4] dark:border-[#3A342E] hover:border-[#D97757]/50"
                }`}
              >
                {opt.label}
              </button>
            );
          })}
        </div>
        <span className="text-[11px] font-mono text-[var(--wasat-text-muted)]">
          目前生效：{effectiveProtocolLabel}
        </span>
      </div>

      <div className="space-y-1.5">
        {GATE_ITEMS.map((g) => (
          <label
            key={g.key}
            className="flex items-center justify-between gap-3 rounded-xl border border-[#E6DCCE] dark:border-[#3A342E] bg-[#FAF6F0]/75 dark:bg-[#211E1B] px-3.5 py-2.5 cursor-pointer hover:border-[#D97757]/45 transition-colors select-none"
          >
            <span className="font-bold text-[var(--wasat-text)] truncate">{g.label}</span>
            <input
              type="checkbox"
              checked={gatesDraft[g.key]}
              onChange={(e) => setGatesDraft((prev) => ({ ...prev, [g.key]: e.target.checked }))}
              className="w-4 h-4 rounded accent-[#D97757] dark:accent-[#E88D6D] cursor-pointer shrink-0"
            />
          </label>
        ))}
      </div>

      {feedback && (
        <div className={`px-3 py-2 rounded-xl text-[11px] font-semibold flex items-center gap-2 border ${feedback.isErr ? "bg-rose-50 dark:bg-rose-950/40 text-rose-600 dark:text-rose-300 border-rose-200 dark:border-rose-800" : "bg-[#4F8A6E]/[0.12] text-[#3D6E56] dark:text-[#86C4A4] border-[#4F8A6E]/30"}`}>
          {feedback.isErr ? <XCircle className="w-3.5 h-3.5 shrink-0" /> : <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />}
          <span>{feedback.text}</span>
        </div>
      )}

      <div className="pt-2 border-t border-dashed border-[#E6DCCE] dark:border-[#3A342E] space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <button type="button" onClick={() => setShowTraces((v) => !v)} className="inline-flex items-center gap-1 text-[11px] font-bold text-[var(--wasat-text-muted)] hover:text-[#D97757] dark:hover:text-[#E88D6D] transition-colors">
              {showTraces ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
              <span>查看最近分流紀錄（最多 20 筆）</span>
            </button>
            {showTraces && (
              <button type="button" onClick={() => void loadTraces()} disabled={loadingTraces} className="inline-flex items-center gap-1 px-2 py-0.5 rounded-lg border border-[#DFD4C4] dark:border-[#3A342E] bg-[#FFFDF9] dark:bg-[#26221F] text-[11px] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] transition-colors">
                <RotateCw className={`w-3 h-3 ${loadingTraces ? "animate-spin" : ""}`} />
                <span>重新整理</span>
              </button>
            )}
          </div>

          <button type="button" disabled={saving} onClick={() => void handleSave()} className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white text-[11px] font-bold shadow-sm disabled:opacity-50 transition-colors">
            <Save className="w-3.5 h-3.5" />
            <span>{saving ? "儲存中..." : "儲存設定"}</span>
          </button>
        </div>

        {showTraces && (
          <div className="rounded-xl border border-[#E6DCCE] dark:border-[#3A342E] bg-[#FFFDF9] dark:bg-[#191614] overflow-hidden text-[11px]">
            {traces.length === 0 ? (
              <div className="p-3 text-center text-[var(--wasat-text-muted)]">尚無分流追蹤紀錄</div>
            ) : (
              <div className="divide-y divide-[#EFEAE0] dark:divide-[#2E2925] max-h-56 overflow-y-auto">
                {traces.map((t, idx) => (
                  <div key={`${t.created_at}-${idx}`} className="px-3 py-2 flex flex-wrap items-center gap-2">
                    <span className="font-mono text-[10px] text-[var(--wasat-text-muted)] shrink-0">{t.created_at.slice(11, 19)}</span>
                    <span className="px-1.5 py-0.5 rounded bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D] font-semibold shrink-0">{GATE_LABELS[t.gate]}</span>
                    <span className="font-mono text-[var(--wasat-text-muted)] shrink-0">{t.latency_ms}ms</span>
                    {t.fallback && (
                      <span className="px-1.5 py-0.5 rounded bg-amber-50 dark:bg-amber-950/60 text-amber-700 dark:text-amber-300 font-semibold shrink-0">退回完整</span>
                    )}
                    <span className="font-mono text-[var(--wasat-text)] truncate flex-1 min-w-[140px]">{t.summary}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );

  return embedded ? content : <WarmInteractiveCard glowTone="amber" padding="md">{content}</WarmInteractiveCard>;
};
