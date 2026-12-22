import React, { useState, useEffect, useCallback } from "react";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import {
  proactiveApi,
  type ProactiveConfigResponse,
  type ProactiveRuleCreate,
  type ProactiveRuleResponse,
} from "@/api/proactive";
import type { RoleAssignmentState } from "@/api/modelRoles";
import { useAppStore } from "@/stores/useAppStore";
import { DOW_OPTIONS, ProactiveRuleForm } from "@/components/settings/ProactiveRuleForm";
import { AlertTriangle, ArrowUp, Sparkles, Plus, Trash2, Zap, Moon, Cpu, CheckCircle2 } from "lucide-react";

interface Props {
  workerRole: RoleAssignmentState | null;
}

export const ProactiveCompanionPanel: React.FC<Props> = ({ workerRole }) => {
  const { appEnv } = useAppStore();
  const isDev = appEnv === "development";

  const [config, setConfig] = useState<ProactiveConfigResponse | null>(null);
  const [rules, setRules] = useState<ProactiveRuleResponse[]>([]);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [triggeringId, setTriggeringId] = useState<number | null>(null);
  const [showAdd, setShowAdd] = useState(false);
  const [deskKeywords, setDeskKeywords] = useState("");

  const loadAll = useCallback(async () => {
    const [cfg, rList] = await Promise.all([
      proactiveApi.getConfig().catch(() => null),
      proactiveApi.listRules().catch(() => []),
    ]);
    if (cfg) {
      setConfig(cfg);
      setDeskKeywords(cfg.desk_whitelist_keywords ?? "");
    }
    setRules(rList);
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleSaveConfig = async (patch: {
    quiet_start?: string;
    quiet_end?: string;
    desk_whitelist_keywords?: string;
  }) => {
    const updated = await proactiveApi.updateConfig(patch);
    setConfig(updated);
    setDeskKeywords(updated.desk_whitelist_keywords ?? "");
    setStatusMsg("主動陪伴設定已更新");
    setTimeout(() => setStatusMsg(null), 2500);
  };

  const handleToggleRule = async (rule: ProactiveRuleResponse) => {
    await proactiveApi.updateRule(rule.id, { enabled: !rule.enabled });
    await loadAll();
  };

  const handleToggleDeskOnly = async (rule: ProactiveRuleResponse) => {
    await proactiveApi.updateRule(rule.id, { desk_only: !rule.desk_only });
    await loadAll();
  };

  const handleDeleteRule = async (rule: ProactiveRuleResponse) => {
    if (!window.confirm(`確定要刪除規則「${rule.name}」嗎？`)) return;
    await proactiveApi.deleteRule(rule.id);
    await loadAll();
  };

  const handleTriggerNow = async (rule: ProactiveRuleResponse) => {
    setTriggeringId(rule.id);
    setStatusMsg(null);
    try {
      const res = await proactiveApi.triggerRule(rule.id, true);
      setStatusMsg(
        res.status === "triggered"
          ? `已試跑「${rule.name}」並寫入聊天室：${res.content.slice(0, 36)}...`
          : `跳過執行：${res.reason}`
      );
      await loadAll();
    } finally {
      setTriggeringId(null);
    }
  };

  const handleCreateRule = async (payload: ProactiveRuleCreate) => {
    await proactiveApi.createRule(payload);
    setShowAdd(false);
    await loadAll();
  };

  const formatScheduleDesc = (r: ProactiveRuleResponse) => {
    if (r.trigger_type === "interval") return `每 ${r.interval_minutes ?? 60} 分鐘`;
    if (r.trigger_type === "daily") return `每日 ${r.time_of_day ?? "15:00"}`;
    if (r.trigger_type === "weekly") {
      const dow = DOW_OPTIONS.find((d) => d.value === r.day_of_week)?.label ?? r.day_of_week;
      return `每${dow} ${r.time_of_day ?? "20:30"}`;
    }
    if (r.trigger_type === "monthly") return `每月 ${r.day_of_month ?? 1} 日 ${r.time_of_day ?? "20:00"}`;
    return `Cron: ${r.cron_expr}`;
  };

  return (
    <WarmInteractiveCard glowTone="terracotta" padding="md" contentClassName="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-extrabold flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-amber-500" />
            人設對話式主動陪伴與定期回顧 (Proactive Companion)
          </h2>
          <p className="text-[11px] text-slate-500 mt-0.5">
            定時結合啟用人設、L1 畫像、今日習慣與排程生成溫暖問候，自動寫入主對話串並推播至 Cubic
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowAdd((v) => !v)}
          className="px-3 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white text-xs font-bold flex items-center gap-1.5 shadow-sm transition-colors"
        >
          <Plus className="w-3.5 h-3.5" />
          <span>新增陪伴規則</span>
        </button>
      </div>

      {config?.last_llm_error && (
        <div className="p-2.5 rounded-xl bg-amber-50 dark:bg-amber-950/50 border border-amber-300/80 dark:border-amber-800 text-amber-800 dark:text-amber-200 text-xs flex items-start gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-amber-600 dark:text-amber-400" />
          <div className="min-w-0">
            <div className="font-bold">最近一次主動陪伴背景模型（Worker）呼叫失敗，已降級為純通知：</div>
            <div className="font-mono text-[11px] break-all opacity-90 mt-0.5">{config.last_llm_error}</div>
          </div>
        </div>
      )}

      {statusMsg && (
        <div className="p-2.5 rounded-xl bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300 text-xs font-semibold flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span className="truncate">{statusMsg}</span>
        </div>
      )}

      {config && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-800 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <Moon className="w-4 h-4 text-indigo-500" />
            <span className="font-bold">免打擾時段 (依使用者時區):</span>
            <input
              type="time"
              value={config.quiet_start}
              onChange={(e) => handleSaveConfig({ quiet_start: e.target.value })}
              className="px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 font-mono"
            />
            <span>至</span>
            <input
              type="time"
              value={config.quiet_end}
              onChange={(e) => handleSaveConfig({ quiet_end: e.target.value })}
              className="px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 font-mono"
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-1.5 rounded-lg bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-700/80">
            <div className="flex items-center gap-1.5 min-w-0">
              <Cpu className="w-3.5 h-3.5 text-sky-500 shrink-0" />
              <span className="font-bold text-slate-600 dark:text-slate-300">背景模型：</span>
              <span className="font-mono font-semibold text-indigo-600 dark:text-indigo-300 truncate">
                {workerRole?.effective_model || "跟隨主對話"}
              </span>
              {workerRole?.inherits_chat && (
                <span className="text-[10px] text-slate-400 shrink-0">(跟隨主對話)</span>
              )}
            </div>
            <button
              type="button"
              onClick={() => document.getElementById("model-role-hub")?.scrollIntoView({ behavior: "smooth", block: "start" })}
              className="text-[11px] font-bold text-indigo-600 dark:text-indigo-400 hover:underline flex items-center gap-0.5 shrink-0"
            >
              <span>前往角色中心調整</span>
              <ArrowUp className="w-3 h-3" />
            </button>
          </div>

          <div className="md:col-span-2 pt-2 border-t border-slate-200/80 dark:border-slate-700/80 space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-bold">🖥️ 桌前行程白名單關鍵字:</span>
              <input
                type="text"
                value={deskKeywords}
                onChange={(e) => setDeskKeywords(e.target.value)}
                placeholder="寫程式,讀書,辦公,自習,coding,study,work,focus"
                className="flex-1 min-w-[220px] px-2.5 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
              />
              <button
                type="button"
                onClick={() => handleSaveConfig({ desk_whitelist_keywords: deskKeywords })}
                className="px-3 py-1 rounded-lg bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white font-bold transition-colors"
              >
                儲存
              </button>
            </div>
            <p className="text-[10px] text-slate-500">
              勾選「僅桌前空檔提醒」的規則在進行中行程命中白名單時仍會提醒，其餘外出／會議行程自動靜默；亦可直接跟夥伴說記進 L1 規則（例：「行程寫圖書館我也算在電腦前」或「行程寫羽球不要提醒喝水」）。
            </p>
          </div>
        </div>
      )}

      {showAdd && <ProactiveRuleForm onCreate={handleCreateRule} />}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {rules.map((r) => (
          <div
            key={r.id}
            className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 flex flex-col justify-between gap-2.5 bg-slate-50/40 dark:bg-slate-900/40"
          >
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-xs font-extrabold">{r.name}</span>
                  <span className="text-[10px] px-2 py-0.5 rounded-full bg-slate-200/70 dark:bg-slate-800 font-mono">
                    {formatScheduleDesc(r)}
                  </span>
                </div>
                <p className="text-[11px] text-slate-500 mt-1 line-clamp-2">
                  {r.prompt_hint || "依目前生活上下文自然問候"}
                </p>
                <label className="mt-2 inline-flex items-center gap-1.5 text-[11px] text-slate-600 dark:text-slate-300 cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={Boolean(r.desk_only)}
                    onChange={() => handleToggleDeskOnly(r)}
                    className="w-3.5 h-3.5 rounded text-indigo-600 cursor-pointer"
                  />
                  <span>🖥️ 僅桌前空檔提醒（忙碌行程／番茄鐘中自動靜默）</span>
                </label>
              </div>
              <input
                type="checkbox"
                checked={r.enabled}
                onChange={() => handleToggleRule(r)}
                title="啟用或停用此規則"
                className="w-4 h-4 rounded text-indigo-600 cursor-pointer shrink-0 mt-0.5"
              />
            </div>

            <div className="flex items-center justify-between pt-2 border-t border-slate-200/60 dark:border-slate-800 text-[11px]">
              <span className="text-slate-400 font-mono">
                {r.last_triggered_at ? `上次觸發: ${r.last_triggered_at.slice(0, 16)}` : "尚未觸發"}
              </span>
              <div className="flex items-center gap-1.5">
                {isDev && (
                  <button
                    type="button"
                    onClick={() => handleTriggerNow(r)}
                    disabled={triggeringId === r.id}
                    className="px-2.5 py-1 rounded-lg bg-amber-500/10 hover:bg-amber-500/20 text-amber-600 dark:text-amber-400 border border-amber-500/30 font-bold flex items-center gap-1"
                  >
                    <Zap className="w-3 h-3" />
                    <span>{triggeringId === r.id ? "生成中..." : "⚡ 立即試跑"}</span>
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => handleDeleteRule(r)}
                  className="p-1 rounded-lg text-slate-400 hover:text-rose-500"
                  title="刪除規則"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>
    </WarmInteractiveCard>
  );
};
