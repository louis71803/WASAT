import React, { useCallback, useEffect, useState } from "react";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import {
  decisionApi,
  type DecisionApiProtocol,
  type DecisionConfigResponse,
  type DecisionTraceItem,
} from "@/api/decision";
import { ChevronDown, ChevronRight, GitBranch, RotateCw, ShieldCheck } from "lucide-react";

interface Props {
  refreshKey?: number;
}

const GATE_LABELS: Record<DecisionTraceItem["gate"], string> = {
  turn_router: "Gate 1 分流",
  forget_gate: "Gate 2 遺忘鎖",
  schedule_guard: "Gate 3 行程靜默",
};

const PROTOCOL_OPTIONS: ReadonlyArray<{
  value: DecisionApiProtocol;
  label: string;
  title: string;
}> = [
  { value: "auto", label: "✨ 自動偵測（推薦）", title: "依模型名稱自動判定 System One 或 Chat JSON" },
  { value: "systemone", label: "⚡ System One (/v1/systemone)", title: "適用 wasat-decision / gemini-decision-2 / bespoke/nimble" },
  { value: "chat_json", label: "💬 OpenAI Chat JSON", title: "適用一般輕量聊天模型如 gpt-4o-mini、qwen2.5" },
];

export const DecisionGatePanel: React.FC<Props> = ({ refreshKey = 0 }) => {
  const [config, setConfig] = useState<DecisionConfigResponse | null>(null);
  const [savingKey, setSavingKey] = useState<string | null>(null);
  const [showTraces, setShowTraces] = useState(false);
  const [traces, setTraces] = useState<DecisionTraceItem[]>([]);
  const [loadingTraces, setLoadingTraces] = useState(false);

  const loadConfig = useCallback(async () => {
    const res = await decisionApi.getConfig().catch(() => null);
    if (res) setConfig(res);
  }, []);

  const loadTraces = useCallback(async () => {
    setLoadingTraces(true);
    const list = await decisionApi.getRecentTraces().catch(() => []);
    setTraces(list);
    setLoadingTraces(false);
  }, []);

  useEffect(() => {
    void loadConfig();
  }, [loadConfig, refreshKey]);

  useEffect(() => {
    if (showTraces) void loadTraces();
  }, [showTraces, loadTraces]);

  const updateProtocol = async (nextProtocol: DecisionApiProtocol) => {
    setSavingKey("api_protocol");
    try {
      const updated = await decisionApi.updateConfig({ api_protocol: nextProtocol });
      setConfig(updated);
    } finally {
      setSavingKey(null);
    }
  };

  const toggleGate = async (
    key: "turn_router_enabled" | "forget_gate_enabled" | "schedule_guard_enabled",
    nextValue: boolean
  ) => {
    setSavingKey(key);
    try {
      const updated = await decisionApi.updateConfig({ [key]: nextValue });
      setConfig(updated);
    } finally {
      setSavingKey(null);
    }
  };

  if (!config) return null;

  const effectiveProtocolLabel =
    config.effective_protocol === "systemone"
      ? "System One (/v1/systemone)"
      : "OpenAI Chat JSON";

  const gates: ReadonlyArray<{
    key: "turn_router_enabled" | "forget_gate_enabled" | "schedule_guard_enabled";
    title: string;
    desc: string;
    checked: boolean;
  }> = [
    {
      key: "turn_router_enabled",
      title: "Gate 1｜對話前置工具分流 ＋ 條件記憶召回 ＋ 即時讀空氣",
      desc: "依語意動態精簡 9 大工具域（純閒聊省 >93% 工具 Token），保留 5 項活躍狀態硬鎖與常駐偏好工具",
      checked: config.turn_router_enabled,
    },
    {
      key: "forget_gate_enabled",
      title: "Gate 2｜安全遺忘客觀確認鎖（≥ 0.90 信心門檻）",
      desc: "針對對話中的不可逆遺忘執行指令，獨立驗證是否為明確無歧義同意（不影響網頁安全遺忘精靈）",
      checked: config.forget_gate_enabled,
    },
    {
      key: "schedule_guard_enabled",
      title: "Gate 3｜未知行程語意桌前靜默裁決（整場行程快取 1 次）",
      desc: "僅對未命中 L1 黑白名單的灰色進行中行程判定是否適合喝水／護眼提醒，並以快取零阻塞同步至在席引擎",
      checked: config.schedule_guard_enabled,
    },
  ];

  return (
    <WarmInteractiveCard glowTone="amber" padding="md" contentClassName="space-y-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-extrabold flex items-center gap-2">
            <GitBranch className="w-4 h-4 text-violet-500" />
            <span>🎯 選配 Decision 決策閘門</span>
          </h2>
          <p className="text-[11px] text-slate-500 mt-0.5">
            未指派模型或端點逾時（4.0 秒）時自動 Fail-Open 退回原生全工具流程，確保零中斷
          </p>
        </div>

        {config.role_configured ? (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-mono bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800">
            <ShieldCheck className="w-3.5 h-3.5" />
            <span>已就緒：{config.effective_model}</span>
          </span>
        ) : (
          <a
            href="#model-role-hub"
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-semibold bg-amber-50 text-amber-700 border border-amber-200 hover:bg-amber-100 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800"
          >
            尚未指派決策模型 → 前往角色中心設定
          </a>
        )}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 rounded-xl bg-slate-50 dark:bg-slate-950/50 border border-slate-200/80 dark:border-slate-800">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] font-bold text-slate-600 dark:text-slate-300 mr-1">決策 API 協議：</span>
          {PROTOCOL_OPTIONS.map((opt) => {
            const active = config.api_protocol === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                title={opt.title}
                disabled={savingKey === "api_protocol"}
                onClick={() => void updateProtocol(opt.value)}
                className={`px-2.5 py-1 rounded-full text-[11px] font-semibold border transition-colors ${
                  active
                    ? "bg-[#D97757] dark:bg-[#E88D6D] text-white border-[#D97757] shadow-sm"
                    : "bg-[var(--wasat-surface)] text-[var(--wasat-text-muted)] border-[var(--wasat-border)] hover:border-[#D97757]/50"
                }`}
              >
                {opt.label}
              </button>
            );
          })}
        </div>
        <span className="text-[10px] font-mono text-slate-500 dark:text-slate-400">
          目前生效：{effectiveProtocolLabel}
        </span>
      </div>

      <div className="space-y-2">
        {gates.map((g) => (
          <label
            key={g.key}
            className="flex items-start gap-2.5 p-2.5 rounded-xl border border-slate-200/80 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-950/40 cursor-pointer"
          >
            <input
              type="checkbox"
              checked={g.checked}
              disabled={savingKey === g.key}
              onChange={(e) => void toggleGate(g.key, e.target.checked)}
              className="mt-0.5 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
            />
            <div className="min-w-0">
              <div className="text-xs font-bold text-slate-800 dark:text-slate-100">{g.title}</div>
              <div className="text-[11px] text-slate-500">{g.desc}</div>
            </div>
          </label>
        ))}
      </div>

      <div className="pt-1 border-t border-slate-100 dark:border-slate-800">
        <div className="flex items-center justify-between">
          <button
            type="button"
            onClick={() => setShowTraces((v) => !v)}
            className="inline-flex items-center gap-1 text-[11px] font-bold text-slate-600 dark:text-slate-300 hover:text-indigo-600"
          >
            {showTraces ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
            <span>🔍 查看最近決策分流紀錄（最多 20 筆，已脫敏）</span>
          </button>
          {showTraces && (
            <button
              type="button"
              onClick={() => void loadTraces()}
              disabled={loadingTraces}
              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-lg border border-slate-200 dark:border-slate-700 text-[11px] text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              <RotateCw className={`w-3 h-3 ${loadingTraces ? "animate-spin" : ""}`} />
              <span>重新整理</span>
            </button>
          )}
        </div>

        {showTraces && (
          <div className="mt-2.5 rounded-xl border border-slate-200 dark:border-slate-800 overflow-hidden text-[11px]">
            {traces.length === 0 ? (
              <div className="p-3 text-center text-slate-400">尚無決策追蹤紀錄</div>
            ) : (
              <div className="divide-y divide-slate-100 dark:divide-slate-800 max-h-56 overflow-y-auto">
                {traces.map((t, idx) => (
                  <div key={`${t.created_at}-${idx}`} className="px-3 py-2 flex flex-wrap items-center gap-2">
                    <span className="font-mono text-[10px] text-slate-400 shrink-0">{t.created_at.slice(11, 19)}</span>
                    <span className="px-1.5 py-0.5 rounded bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D] font-semibold shrink-0">
                      {GATE_LABELS[t.gate]}
                    </span>
                    <span className="font-mono text-slate-500 shrink-0">{t.latency_ms}ms</span>
                    {t.fallback && (
                      <span className="px-1.5 py-0.5 rounded bg-amber-50 dark:bg-amber-950/60 text-amber-700 dark:text-amber-300 font-semibold shrink-0">
                        Fail-Open
                      </span>
                    )}
                    <span className="font-mono text-slate-700 dark:text-slate-200 truncate flex-1 min-w-[140px]">
                      {t.summary}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </WarmInteractiveCard>
  );
};
