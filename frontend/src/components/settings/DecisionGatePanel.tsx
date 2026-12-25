import React, { useCallback, useEffect, useState } from "react";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import {
  decisionApi,
  type AvatarCapabilitiesPayload,
  type DecisionApiProtocol,
  type DecisionConfigResponse,
  type DecisionTraceItem,
} from "@/api/decision";
import { ChevronDown, ChevronRight, GitBranch, RotateCw, ShieldCheck } from "lucide-react";

interface Props {
  refreshKey?: number;
  embedded?: boolean;
}

const GATE_LABELS: Record<DecisionTraceItem["gate"], string> = {
  turn_router: "智慧分流",
  forget_gate: "遺忘安全鎖",
  schedule_guard: "行程靜默",
  avatar_director: "表情導演",
};

const PROTOCOL_OPTIONS: ReadonlyArray<{
  value: DecisionApiProtocol;
  label: string;
  title: string;
}> = [
  { value: "auto", label: "✨ 自動偵測（推薦）", title: "依模型名稱自動選擇最佳協議" },
  { value: "systemone", label: "⚡ 專用高速協議 (System One)", title: "適用 System One 專用分類模型" },
  { value: "chat_json", label: "💬 通用 OpenAI 對話格式", title: "適用一般輕量聊天模型" },
];

export const DecisionGatePanel: React.FC<Props> = ({ refreshKey = 0, embedded = false }) => {
  const [config, setConfig] = useState<DecisionConfigResponse | null>(null);
  const [avatarCaps, setAvatarCaps] = useState<AvatarCapabilitiesPayload | null>(null);
  const [savingKey, setSavingKey] = useState<string | null>(null);
  const [showTraces, setShowTraces] = useState(false);
  const [traces, setTraces] = useState<DecisionTraceItem[]>([]);
  const [loadingTraces, setLoadingTraces] = useState(false);

  const loadConfig = useCallback(async () => {
    const [res, caps] = await Promise.all([
      decisionApi.getConfig().catch(() => null),
      decisionApi.getAvatarCapabilities().catch(() => null),
    ]);
    if (res) setConfig(res);
    if (caps) setAvatarCaps(caps);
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
    key: "turn_router_enabled" | "forget_gate_enabled" | "schedule_guard_enabled" | "avatar_director_enabled",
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
      ? "專用高速協議 (System One)"
      : "通用 OpenAI 格式";

  const gates: ReadonlyArray<{
    key: "turn_router_enabled" | "forget_gate_enabled" | "schedule_guard_enabled" | "avatar_director_enabled";
    title: string;
    desc: string;
    checked: boolean;
    extraHint?: string;
  }> = [
    {
      key: "turn_router_enabled",
      title: "智慧工具分流與語氣感應",
      desc: "自動判斷對話需要哪些功能，純閒聊時大幅精簡負擔，同時確保進行中的記帳與排程絕不漏接",
      checked: config.turn_router_enabled,
    },
    {
      key: "forget_gate_enabled",
      title: "刪除記憶兩步驟安全確認",
      desc: "針對對話中的永久刪除記憶指令，額外驗證是否為明確同意，避免誤刪重要紀錄",
      checked: config.forget_gate_enabled,
    },
    {
      key: "schedule_guard_enabled",
      title: "外出行程自動靜默判斷",
      desc: "對未設定關鍵字的進行中行程，自動判斷是否正在外出或開會，避免在不方便時打擾",
      checked: config.schedule_guard_enabled,
    },
    {
      key: "avatar_director_enabled",
      title: "夥伴表情與動作導演",
      desc: "對話後自動依語氣演出 2.5D 表情、動作與漫畫特效（未設分流模型時自動使用零成本語意規則）",
      checked: config.avatar_director_enabled,
      extraHint: avatarCaps
        ? `已自動對齊角色能力：${avatarCaps.pack_name || avatarCaps.pack_id}（${avatarCaps.expressions.length} 表情 · ${avatarCaps.motions.length} 動作 · ${avatarCaps.fx_params.length} 特效）`
        : undefined,
    },
  ];

  const content = (
    <div className="space-y-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          {!embedded && (
            <h2 className="text-sm font-extrabold flex items-center gap-2">
              <GitBranch className="w-4 h-4 text-violet-500" />
              <span>智慧分流與安全確認</span>
            </h2>
          )}
          <p className="text-[11px] text-[var(--wasat-text-muted)]">
            未指派模型或連線逾時（4 秒）時自動退回完整模式，確保對話零中斷
          </p>
        </div>

        {config.role_configured ? (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-mono bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800">
            <ShieldCheck className="w-3.5 h-3.5" />
            <span>已就緒：{config.effective_model}</span>
          </span>
        ) : (
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-semibold bg-amber-50 text-amber-700 border border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800">
            尚未指派分流模型（可於上方選擇）
          </span>
        )}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 rounded-xl bg-slate-50 dark:bg-slate-950/50 border border-slate-200/80 dark:border-slate-800">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] font-bold text-slate-600 dark:text-slate-300 mr-1">通訊格式：</span>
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
              {g.extraHint && (
                <div className="mt-1 text-[10px] font-mono text-[#4F8A6E] dark:text-[#6EB08F]">
                  {g.extraHint}
                </div>
              )}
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
                        退回完整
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
    </div>
  );

  if (embedded) return content;

  return (
    <WarmInteractiveCard glowTone="amber" padding="md">
      {content}
    </WarmInteractiveCard>
  );
};
