import React, { useEffect, useState } from "react";
import type { PersonaResponse } from "@/api/agent";
import type { GuideSlug } from "@/api/guides";
import {
  modelRolesApi,
  type ModelRoleName,
  type ModelRolesResponse,
  type RoleConnectionTestResponse,
} from "@/api/modelRoles";
import type { LLMProviderResponse } from "@/api/settings";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { DecisionGatePanel } from "@/components/settings/DecisionGatePanel";
import { FeatureModulesPanel } from "@/components/settings/FeatureModulesPanel";
import { GuideDocModal } from "@/components/settings/GuideDocModal";
import { MemoryMaintenancePanel } from "@/components/settings/MemoryMaintenancePanel";
import {
  ModelRoleAccordionRow,
  type RoleDraft,
  type RoleMetaItem,
} from "@/components/settings/ModelRoleAccordionRow";
import { ProactiveCompanionPanel } from "@/components/settings/ProactiveCompanionPanel";
import { SemanticMemoryPanel } from "@/components/settings/SemanticMemoryPanel";
import { VisionRolePanel } from "@/components/settings/VisionRolePanel";
import { CheckCircle2, Save, SlidersHorizontal, XCircle } from "lucide-react";

interface Props {
  providers: LLMProviderResponse[];
  roles: ModelRolesResponse | null;
  activePersona?: PersonaResponse | null;
  defaultExpandedRole?: ModelRoleName | null;
  refreshKey?: number;
  embedded?: boolean;
  onSaved: () => Promise<void>;
  onFeatureTogglesUpdated?: () => void;
}

const ROLE_META: ReadonlyArray<RoleMetaItem> = [
  { key: "chat", label: "💬 主對話 (Chat)", desc: "日常聊天、排程管理與記帳（點擊展開陪伴與護眼設定）", emptyModelLabel: "使用供應商預設模型" },
  { key: "worker", label: "⚡ 背景任務 (Worker)", desc: "主動陪伴、護眼提醒、日記批註、月報與夜間記憶整理（點擊展開功能開關）", emptyModelLabel: "跟隨主對話模型" },
  { key: "embedding", label: "🧠 語意記憶 (Embedding)", desc: "跨對話語意記憶（點擊展開語意搜尋與索引設定）", emptyModelLabel: "未指派（請選擇 Embedding 模型）" },
  { key: "vision", label: "👁️ 視覺閱讀 (Vision)", desc: "圖片、PDF、貼圖與梗圖辨識（點擊展開清理工具與手冊）", emptyModelLabel: "跟隨主對話模型" },
  { key: "decision", label: "🎯 智慧分流 (Decision)", desc: "訊息自動分類與安全確認（支援 System One / OpenAI）", emptyModelLabel: "未啟用（留空）" },
];

const ROLE_GUIDES: Record<ModelRoleName, { slug: GuideSlug; title: string }> = {
  chat: { slug: "role-chat", title: "主對話 — 你的專屬日常夥伴" },
  worker: { slug: "role-worker", title: "背景任務 — 幕後整理小幫手" },
  embedding: { slug: "role-embedding", title: "語意記憶 — 幫夥伴記住長遠往事" },
  vision: { slug: "role-vision", title: "視覺閱讀 — 看懂照片、PDF 與梗圖" },
  decision: { slug: "role-decision", title: "智慧分流 — 秒速判斷的省電小腦" },
};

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

export const ModelRoleAssignmentCard: React.FC<Props> = ({
  providers,
  roles,
  activePersona = null,
  defaultExpandedRole = null,
  refreshKey = 0,
  embedded = false,
  onSaved,
  onFeatureTogglesUpdated,
}) => {
  const [draft, setDraft] = useState<Record<ModelRoleName, RoleDraft>>(EMPTY_DRAFT);
  const [manualMode, setManualMode] = useState<Record<ModelRoleName, boolean>>(EMPTY_MANUAL);
  const [expandedRole, setExpandedRole] = useState<ModelRoleName | null>(defaultExpandedRole);

  useEffect(() => {
    if (defaultExpandedRole) setExpandedRole(defaultExpandedRole);
  }, [defaultExpandedRole]);
  const [testingRole, setTestingRole] = useState<ModelRoleName | null>(null);
  const [testResults, setTestResults] = useState<Partial<Record<ModelRoleName, RoleConnectionTestResponse>>>({});
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<{ text: string; isErr: boolean } | null>(null);
  const [activeGuide, setActiveGuide] = useState<{ slug: GuideSlug; title: string } | null>(null);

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
      const res = await modelRolesApi.testRole(role, { provider_id: draft[role].provider_id, model: draft[role].model });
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
      setFeedback({ text: "模型角色分配已儲存並即時生效！", isErr: false });
    } catch (err) {
      setFeedback({ text: `儲存失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setSaving(false);
    }
  };

  const renderExpandedContent = (role: ModelRoleName): React.ReactNode => {
    if (role === "chat") {
      return <ProactiveCompanionPanel embedded />;
    }
    if (role === "worker") {
      return (
        <div className="space-y-5">
          <FeatureModulesPanel embedded onUpdated={onFeatureTogglesUpdated} />
          <div className="border-t border-dashed border-[var(--wasat-border)] pt-4">
            <MemoryMaintenancePanel activePersona={activePersona} />
          </div>
        </div>
      );
    }
    if (role === "embedding") {
      return (
        <SemanticMemoryPanel
          embedded
          embeddingRole={roles?.embedding ?? null}
          decisionConfigured={Boolean(roles?.decision?.configured)}
          refreshKey={refreshKey}
        />
      );
    }
    if (role === "vision") {
      return <VisionRolePanel onOpenGuide={() => setActiveGuide(ROLE_GUIDES.vision)} />;
    }
    return <DecisionGatePanel embedded refreshKey={refreshKey} />;
  };

  const content = (
    <div id="model-role-hub" className="scroll-mt-20 space-y-3.5">
      <h3 className="text-xs font-extrabold flex items-center gap-2 text-[var(--wasat-text)]">
        <SlidersHorizontal className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
        模型角色分配（點擊任一列展開對應功能設定）
      </h3>

      {feedback && (
        <div className={`p-2.5 rounded-xl text-xs font-semibold flex items-center gap-2 ${feedback.isErr ? "bg-rose-50 text-rose-600 border border-rose-200 dark:bg-rose-950/50 dark:text-rose-300 dark:border-rose-800" : "bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800"}`}>
          {feedback.isErr ? <XCircle className="w-4 h-4 shrink-0" /> : <CheckCircle2 className="w-4 h-4 shrink-0" />}
          <span>{feedback.text}</span>
        </div>
      )}

      <div className="divide-y divide-[var(--wasat-border)] border border-[var(--wasat-border)] rounded-xl overflow-hidden">
        {ROLE_META.map((meta) => (
          <ModelRoleAccordionRow
            key={meta.key}
            meta={meta}
            item={draft[meta.key]}
            chatModel={draft.chat.model}
            chatProvider={chatProvider}
            providers={providers}
            models={getModelsForRole(meta.key)}
            isManual={manualMode[meta.key]}
            isExpanded={expandedRole === meta.key}
            testing={testingRole === meta.key}
            testResult={testResults[meta.key]}
            onToggleExpand={() => setExpandedRole((prev) => (prev === meta.key ? null : meta.key))}
            onChangeDraft={(patch) => updateRoleDraft(meta.key, patch)}
            onChangeManualMode={(manual) => setManualMode((prev) => ({ ...prev, [meta.key]: manual }))}
            onTest={() => void handleTestRole(meta.key)}
            onOpenGuide={() => setActiveGuide(ROLE_GUIDES[meta.key])}
          >
            {renderExpandedContent(meta.key)}
          </ModelRoleAccordionRow>
        ))}
      </div>

      <div className="flex justify-end pt-1">
        <button
          type="button"
          onClick={handleSaveRoles}
          disabled={saving}
          className="px-4 py-2 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white text-xs font-bold flex items-center gap-1.5 shadow-sm disabled:opacity-50 transition-colors"
        >
          <Save className="w-3.5 h-3.5" />
          <span>{saving ? "儲存中..." : "儲存角色分配"}</span>
        </button>
      </div>

      <GuideDocModal
        open={activeGuide !== null}
        slug={activeGuide?.slug ?? "role-chat"}
        title={activeGuide?.title ?? ""}
        onClose={() => setActiveGuide(null)}
      />
    </div>
  );

  return embedded ? content : <WarmInteractiveCard glowTone="terracotta" padding="md">{content}</WarmInteractiveCard>;
};
