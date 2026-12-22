import React, { useEffect, useState } from "react";
import {
  modelRolesApi,
  type ModelRoleName,
  type ModelRolesResponse,
  type RoleConnectionTestResponse,
} from "@/api/modelRoles";
import type { LLMProviderResponse } from "@/api/settings";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { WarmSelect } from "@/components/common/WarmSelect";
import { CheckCircle2, RotateCw, Save, SlidersHorizontal, XCircle } from "lucide-react";

interface Props {
  providers: LLMProviderResponse[];
  roles: ModelRolesResponse | null;
  onSaved: () => Promise<void>;
}

interface RoleDraft {
  provider_id: number | null;
  model: string;
}

const MANUAL_OPTION = "__MANUAL__";

const ROLE_META: ReadonlyArray<{
  key: ModelRoleName;
  label: string;
  desc: string;
  emptyModelLabel: string;
}> = [
  { key: "chat", label: "💬 主對話 (Chat)", desc: "日常聊天、工具呼叫與記帳", emptyModelLabel: "使用供應商預設模型" },
  { key: "worker", label: "⚡ 背景任務 (Worker)", desc: "主動陪伴、護眼橋接、日記批註、月報、L4 做夢", emptyModelLabel: "跟隨主對話模型" },
  { key: "embedding", label: "🧠 語意記憶 (Embedding)", desc: "L2 向量檢索（需選擇 Embedding 模型）", emptyModelLabel: "未指派（請選擇 Embedding 模型）" },
  { key: "vision", label: "👁️ 視覺閱讀 (Vision)", desc: "圖片與 PDF 多模態閱讀（方案 C 黃金混合）", emptyModelLabel: "跟隨主對話模型" },
  { key: "decision", label: "🎯 決策閘門 (Decision)", desc: "輕量分類、前置分流與確認鎖（支援 System One / OpenAI）", emptyModelLabel: "未啟用（留空）" },
];

const EMPTY_DRAFT: Record<ModelRoleName, RoleDraft> = {
  chat: { provider_id: null, model: "" },
  worker: { provider_id: null, model: "" },
  embedding: { provider_id: null, model: "" },
  vision: { provider_id: null, model: "" },
  decision: { provider_id: null, model: "" },
};

const EMPTY_MANUAL: Record<ModelRoleName, boolean> = {
  chat: false, worker: false, embedding: false, vision: false, decision: false,
};

export const ModelRoleAssignmentCard: React.FC<Props> = ({ providers, roles, onSaved }) => {
  const [draft, setDraft] = useState<Record<ModelRoleName, RoleDraft>>(EMPTY_DRAFT);
  const [manualMode, setManualMode] = useState<Record<ModelRoleName, boolean>>(EMPTY_MANUAL);
  const [testingRole, setTestingRole] = useState<ModelRoleName | null>(null);
  const [testResults, setTestResults] = useState<Partial<Record<ModelRoleName, RoleConnectionTestResponse>>>({});
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<{ text: string; isErr: boolean } | null>(null);

  useEffect(() => {
    if (!roles) return;
    setDraft({
      chat: { provider_id: roles.chat.provider_id, model: roles.chat.model },
      worker: { provider_id: roles.worker.provider_id, model: roles.worker.model },
      embedding: { provider_id: roles.embedding.provider_id, model: roles.embedding.model },
      vision: { provider_id: roles.vision.provider_id, model: roles.vision.model },
      decision: { provider_id: roles.decision.provider_id, model: roles.decision.model },
    });
  }, [roles]);

  const chatProvider =
    providers.find((p) => p.id === draft.chat.provider_id) ?? providers.find((p) => p.is_active) ?? providers[0] ?? null;

  const getModelsForRole = (role: ModelRoleName): string[] => {
    const pid = draft[role].provider_id;
    const prov = pid !== null ? providers.find((p) => p.id === pid) ?? chatProvider : chatProvider;
    const base = prov?.cached_models ?? [];
    const cur = draft[role].model.trim();
    return cur && !base.includes(cur) ? [...base, cur] : base;
  };

  const updateRoleDraft = (role: ModelRoleName, patch: Partial<RoleDraft>) => {
    setDraft((prev) => ({ ...prev, [role]: { ...prev[role], ...patch } }));
    setTestResults((prev) => {
      const next = { ...prev };
      delete next[role];
      return next;
    });
  };

  const handleTestRole = async (role: ModelRoleName) => {
    setTestingRole(role);
    try {
      const res = await modelRolesApi.testRole(role, {
        provider_id: draft[role].provider_id,
        model: draft[role].model,
      });
      setTestResults((prev) => ({ ...prev, [role]: res }));
    } catch (err) {
      setTestResults((prev) => ({
        ...prev,
        [role]: {
          ok: false, role, provider_name: "", model: draft[role].model,
          latency_ms: 0, dimensions: null, message: err instanceof Error ? err.message : String(err),
        },
      }));
    } finally {
      setTestingRole(null);
    }
  };

  const handleSaveRoles = async () => {
    setSaving(true);
    setFeedback(null);
    try {
      await modelRolesApi.updateRoles(draft);
      await onSaved();
      setFeedback({ text: "五角色模型路由分配已儲存並即時生效！", isErr: false });
    } catch (err) {
      setFeedback({ text: `儲存失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setSaving(false);
    }
  };

  return (
    <WarmInteractiveCard id="model-role-hub" glowTone="terracotta" padding="md" className="scroll-mt-20" contentClassName="space-y-4">
      <div>
        <h2 className="text-sm font-extrabold flex items-center gap-2">
          <SlidersHorizontal className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
          🎯 模型角色分配中心（統一路由）
        </h2>
        <p className="text-[11px] text-slate-500 mt-0.5">
          頂部填好 1 組供應商即可為全部角色自由分配模型；留空供應商自動共用主對話連線
        </p>
      </div>

      {feedback && (
        <div className={`p-2.5 rounded-xl text-xs font-semibold flex items-center gap-2 ${feedback.isErr ? "bg-rose-50 text-rose-600 border border-rose-200" : "bg-emerald-50 text-emerald-700 border border-emerald-200"}`}>
          {feedback.isErr ? <XCircle className="w-4 h-4 shrink-0" /> : <CheckCircle2 className="w-4 h-4 shrink-0" />}
          <span>{feedback.text}</span>
        </div>
      )}

      <div className="divide-y divide-slate-100 dark:divide-slate-800 border border-slate-200/80 dark:border-slate-800 rounded-xl overflow-hidden">
        {ROLE_META.map((meta) => {
          const item = draft[meta.key];
          const models = getModelsForRole(meta.key);
          const isManual = manualMode[meta.key];
          const res = testResults[meta.key];
          const emptyModelText =
            meta.key === "worker" || meta.key === "vision"
              ? `${meta.emptyModelLabel}${draft.chat.model ? `（${draft.chat.model}）` : ""}`
              : meta.emptyModelLabel;
          const badgeText = res
            ? res.ok
              ? res.role === "embedding" && res.dimensions !== null
                ? `✓ 維度 ${res.dimensions} · ${res.latency_ms}ms`
                : `✓ ${res.latency_ms}ms`
              : `✕ ${res.message}`
            : "";

          return (
            <div key={meta.key} className="p-3 bg-slate-50/40 dark:bg-slate-900/40 space-y-1.5">
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-2.5 items-center">
                <div className="lg:col-span-4 min-w-0">
                  <div className="text-xs font-bold text-slate-800 dark:text-slate-100">{meta.label}</div>
                  <div className="text-[10px] text-slate-500 truncate">{meta.desc}</div>
                </div>
                <div className="lg:col-span-3">
                  <WarmSelect
                    size="sm"
                    ariaLabel={`${meta.key} 供應商`}
                    value={item.provider_id !== null ? String(item.provider_id) : ""}
                    options={[
                      ...(meta.key !== "chat"
                        ? [{ value: "", label: `跟隨主對話供應商${chatProvider ? `（${chatProvider.name}）` : ""}` }]
                        : []),
                      ...providers.map((p) => ({ value: String(p.id), label: p.name })),
                    ]}
                    onChange={(val) => {
                      const nextPid = val ? Number(val) : null;
                      const picked = nextPid !== null ? providers.find((p) => p.id === nextPid) : null;
                      updateRoleDraft(meta.key, {
                        provider_id: nextPid,
                        ...(meta.key === "chat" && picked ? { model: picked.default_model } : {}),
                      });
                    }}
                  />
                </div>
                <div className="lg:col-span-4">
                  {isManual ? (
                    <div className="flex items-center gap-1.5">
                      <input
                        type="text"
                        value={item.model}
                        onChange={(e) => updateRoleDraft(meta.key, { model: e.target.value })}
                        placeholder="輸入模型名稱，例如 wasat-fast"
                        className="flex-1 min-w-0 px-2.5 py-1.5 text-xs font-mono rounded-xl border border-indigo-300 dark:border-indigo-700 bg-white dark:bg-slate-800"
                      />
                      <button type="button" onClick={() => setManualMode((p) => ({ ...p, [meta.key]: false }))} className="px-2 py-1.5 text-[11px] font-bold rounded-xl border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 shrink-0">
                        清單
                      </button>
                    </div>
                  ) : (
                    <WarmSelect
                      size="sm"
                      ariaLabel={`${meta.key} 模型`}
                      value={item.model}
                      className="font-mono"
                      options={[
                        ...(meta.key !== "chat" ? [{ value: "", label: emptyModelText }] : []),
                        ...(meta.key === "chat" && models.length === 0
                          ? [{ value: item.model, label: item.model || meta.emptyModelLabel }]
                          : []),
                        ...models.map((m) => ({ value: m, label: m })),
                        { value: MANUAL_OPTION, label: "✏️ 手動輸入其他模型名稱…" },
                      ]}
                      onChange={(val) => {
                        if (val === MANUAL_OPTION) {
                          setManualMode((p) => ({ ...p, [meta.key]: true }));
                          return;
                        }
                        updateRoleDraft(meta.key, { model: val });
                      }}
                    />
                  )}
                </div>
                <div className="lg:col-span-1 flex justify-end">
                  <button
                    type="button"
                    onClick={() => handleTestRole(meta.key)}
                    disabled={testingRole === meta.key}
                    className="px-2.5 py-1.5 rounded-xl border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-[11px] font-bold flex items-center gap-1 disabled:opacity-50"
                  >
                    <RotateCw className={`w-3 h-3 ${testingRole === meta.key ? "animate-spin" : ""}`} />
                    <span>測試</span>
                  </button>
                </div>
              </div>
              {res && (
                <div className="flex justify-end">
                  <span title={res.message} className={`text-[10px] font-mono px-2 py-0.5 rounded-full truncate max-w-[280px] border ${res.ok ? "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800" : "bg-rose-50 text-rose-600 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800"}`}>
                    {badgeText}
                  </span>
                </div>
              )}
            </div>
          );
        })}
      </div>

      <div className="flex justify-end pt-1">
        <button type="button" onClick={handleSaveRoles} disabled={saving} className="px-4 py-2 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white text-xs font-bold flex items-center gap-1.5 shadow-sm disabled:opacity-50 transition-colors">
          <Save className="w-3.5 h-3.5" />
          <span>{saving ? "儲存中..." : "💾 儲存角色分配"}</span>
        </button>
      </div>
    </WarmInteractiveCard>
  );
};
