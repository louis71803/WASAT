import React from "react";
import type { ModelRoleName, RoleConnectionTestResponse } from "@/api/modelRoles";
import type { LLMProviderResponse } from "@/api/settings";
import { WarmSelect } from "@/components/common/WarmSelect";
import { BookOpen, ChevronDown, RotateCw } from "lucide-react";

export interface RoleDraft {
  provider_id: number | null;
  model: string;
}

export interface RoleMetaItem {
  key: ModelRoleName;
  label: string;
  desc: string;
  emptyModelLabel: string;
}

const MANUAL_OPTION = "__MANUAL__";

interface Props {
  meta: RoleMetaItem;
  item: RoleDraft;
  chatModel: string;
  chatProvider: LLMProviderResponse | null;
  providers: LLMProviderResponse[];
  models: string[];
  isManual: boolean;
  isExpanded: boolean;
  testing: boolean;
  testResult?: RoleConnectionTestResponse;
  onToggleExpand: () => void;
  onChangeDraft: (patch: Partial<RoleDraft>) => void;
  onChangeManualMode: (manual: boolean) => void;
  onTest: () => void;
  onOpenGuide?: () => void;
  children: React.ReactNode;
}

export const ModelRoleAccordionRow: React.FC<Props> = ({
  meta,
  item,
  chatModel,
  chatProvider,
  providers,
  models,
  isManual,
  isExpanded,
  testing,
  testResult,
  onToggleExpand,
  onChangeDraft,
  onChangeManualMode,
  onTest,
  onOpenGuide,
  children,
}) => {
  const emptyModelText =
    meta.key === "worker" || meta.key === "vision"
      ? `${meta.emptyModelLabel}${chatModel ? `（${chatModel}）` : ""}`
      : meta.emptyModelLabel;

  const badgeText = testResult
    ? testResult.ok
      ? testResult.role === "embedding" && testResult.dimensions !== null
        ? `✓ 維度 ${testResult.dimensions} · ${testResult.latency_ms}ms`
        : `✓ ${testResult.latency_ms}ms`
      : `✕ ${testResult.message}`
    : "";

  const stopProp = (e: React.MouseEvent | React.KeyboardEvent) => e.stopPropagation();

  return (
    <div className="bg-[var(--wasat-surface)]/75 transition-colors">
      <div
        role="button"
        tabIndex={0}
        aria-expanded={isExpanded}
        onClick={onToggleExpand}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            onToggleExpand();
          }
        }}
        className={`p-3 cursor-pointer transition-colors space-y-1.5 ${
          isExpanded ? "bg-[var(--wasat-accent-soft)]/50" : "hover:bg-[var(--wasat-surface-muted)]/60"
        }`}
      >
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-2.5 items-center">
          <div className="lg:col-span-4 min-w-0">
            <div className="flex items-center gap-1 min-w-0">
              <span className="text-xs font-extrabold text-[var(--wasat-text)] truncate">{meta.label}</span>
              {onOpenGuide && (
                <button
                  type="button"
                  title="查看說明手冊"
                  aria-label={`查看 ${meta.label} 說明手冊`}
                  onClick={(e) => {
                    e.stopPropagation();
                    onOpenGuide();
                  }}
                  className="p-1 rounded-lg text-[var(--wasat-text-muted)] hover:text-[#D97757] dark:hover:text-[#E88D6D] hover:bg-[var(--wasat-accent-soft)] transition-colors shrink-0"
                >
                  <BookOpen className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
            <div className="text-[11px] text-[var(--wasat-text-muted)] truncate">{meta.desc}</div>
          </div>

          <div className="lg:col-span-3" onClick={stopProp} onKeyDown={stopProp}>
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
                onChangeDraft({
                  provider_id: nextPid,
                  ...(meta.key === "chat" && picked ? { model: picked.default_model } : {}),
                });
              }}
            />
          </div>

          <div className="lg:col-span-3" onClick={stopProp} onKeyDown={stopProp}>
            {isManual ? (
              <div className="flex items-center gap-1.5">
                <input
                  type="text"
                  value={item.model}
                  onChange={(e) => onChangeDraft({ model: e.target.value })}
                  placeholder="輸入模型名稱"
                  className="flex-1 min-w-0 px-2.5 py-1.5 text-xs font-mono rounded-xl border border-[#D97757]/50 bg-[var(--wasat-surface)]"
                />
                <button
                  type="button"
                  onClick={() => onChangeManualMode(false)}
                  className="px-2 py-1.5 text-[11px] font-bold rounded-xl border border-[var(--wasat-border)] text-[var(--wasat-text-muted)] shrink-0"
                >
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
                    onChangeManualMode(true);
                    return;
                  }
                  onChangeDraft({ model: val });
                }}
              />
            )}
          </div>

          <div className="lg:col-span-2 flex items-center justify-end gap-1.5">
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onTest();
              }}
              disabled={testing}
              className="px-2.5 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:bg-[var(--wasat-surface-muted)] text-[11px] font-bold flex items-center gap-1 disabled:opacity-50"
            >
              <RotateCw className={`w-3 h-3 ${testing ? "animate-spin" : ""}`} />
              <span>測試</span>
            </button>
            <span aria-hidden="true" title={isExpanded ? "收合細部設定" : "展開細部設定"} className="p-1.5 rounded-lg text-[var(--wasat-text-muted)]">
              <ChevronDown className={`w-4 h-4 transition-transform duration-200 ${isExpanded ? "rotate-180 text-[#D97757] dark:text-[#E88D6D]" : ""}`} />
            </span>
          </div>
        </div>

        {testResult && (
          <div className="flex justify-end">
            <span
              title={testResult.message}
              className={`text-[10px] font-mono px-2 py-0.5 rounded-full truncate max-w-[300px] border ${
                testResult.ok
                  ? "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800"
                  : "bg-rose-50 text-rose-600 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800"
              }`}
            >
              {badgeText}
            </span>
          </div>
        )}
      </div>

      {isExpanded && (
        <div className="px-4 py-4 border-t border-dashed border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/40 space-y-4">
          {children}
        </div>
      )}
    </div>
  );
};
