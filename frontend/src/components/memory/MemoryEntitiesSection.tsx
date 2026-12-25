import React, { useMemo, useState } from "react";
import { HeartHandshake, Pencil, Plus, Trash2 } from "lucide-react";
import type { PersonaResponse } from "@/api/agent";
import {
  consolidationApi,
  type PersonEntityItem,
  type PolicyCategory,
  type RelationshipPolicyItem,
} from "@/api/consolidation";
import { MemoryEditModal, type MemoryEditField } from "./MemoryEditModal";
import { MemoryPeopleList } from "./MemoryPeopleList";

interface Props {
  activePersona: PersonaResponse | null;
  people: PersonEntityItem[];
  policies: RelationshipPolicyItem[];
  onChanged: () => Promise<void>;
}

const POLICY_CATEGORIES: { value: PolicyCategory; label: string }[] = [
  { value: "style", label: "風格" },
  { value: "warmth", label: "溫度" },
  { value: "banter", label: "吐槽" },
  { value: "boundary", label: "界限" },
];

const sourceBadge = (source: string) =>
  source === "user_explicit"
    ? { label: "手動鎖定", cls: "bg-[#D97757]/15 text-[#B8593B] dark:bg-[#E88D6D]/20 dark:text-[#F0AD93]" }
    : { label: "做夢演化", cls: "bg-[#4F8A6E]/12 text-[#4F8A6E] dark:bg-[#6EB08F]/18 dark:text-[#6EB08F]" };

export const MemoryEntitiesSection: React.FC<Props> = ({
  activePersona,
  people,
  policies,
  onChanged,
}) => {
  const [modalMode, setModalMode] = useState<"closed" | "add" | "edit">("closed");
  const [editingPol, setEditingPol] = useState<RelationshipPolicyItem | null>(null);
  const [busy, setBusy] = useState(false);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const activePersonaName = activePersona?.name ?? "目前夥伴";

  const runAction = async (fn: () => Promise<void>) => {
    setBusy(true);
    setErrMsg(null);
    try {
      await fn();
      await onChanged();
    } catch (err: unknown) {
      setErrMsg(err instanceof Error ? err.message : "操作失敗");
    } finally {
      setBusy(false);
    }
  };

  const modalFields = useMemo<MemoryEditField[]>(() => {
    if (modalMode === "edit" && editingPol) {
      return [
        { name: "policy_key", label: "規則代號", value: editingPol.policy_key, readOnly: true },
        {
          name: "category",
          label: "分類",
          value: editingPol.category,
          type: "select",
          options: POLICY_CATEGORIES,
        },
      ];
    }
    return [
      {
        name: "policy_key",
        label: "規則代號",
        value: "",
        placeholder: "例如 concise_reply",
        required: true,
      },
      {
        name: "category",
        label: "分類",
        value: "style",
        type: "select",
        options: POLICY_CATEGORIES,
      },
    ];
  }, [modalMode, editingPol]);

  return (
    <div className="space-y-3">
      {errMsg && (
        <div className="p-2 rounded-lg bg-rose-50 dark:bg-rose-950/50 text-rose-600 dark:text-rose-300 text-[10px]">
          {errMsg}
        </div>
      )}

      {/* Per-Persona Relationship Policies */}
      <div className="space-y-1.5">
        <div className="flex items-center justify-between gap-1">
          <span className="text-[11px] font-bold text-[var(--wasat-text)] flex items-center gap-1">
            <HeartHandshake className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
            相處策略 ({policies.length})
          </span>
          <button
            type="button"
            onClick={() => {
              setEditingPol(null);
              setModalMode("add");
            }}
            className="text-[10px] px-1.5 py-0.5 rounded-lg bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D] font-semibold flex items-center gap-0.5"
          >
            <Plus className="w-3 h-3" /> 新增
          </button>
        </div>

        <div className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#D97757]/12 text-[#B8593B] dark:bg-[#E88D6D]/16 dark:text-[#F0AD93]">
          目前顯示：{activePersonaName} 的專屬策略
        </div>

        {policies.length === 0 ? (
          <p className="text-[10px] text-[var(--wasat-text-muted)] text-center py-2">
            「{activePersonaName}」尚無相處策略，做夢或手動新增後會顯示於此。
          </p>
        ) : (
          policies.map((pol) => {
            const badge = sourceBadge(pol.source);
            return (
              <div
                key={pol.id}
                className={`p-2 rounded-xl border text-[11px] space-y-1 ${
                  pol.active
                    ? "bg-[var(--wasat-surface-muted)]/60 border-[var(--wasat-border)]"
                    : "bg-[var(--wasat-surface-muted)]/30 border-[var(--wasat-border)]/60 opacity-65"
                }`}
              >
                <div className="flex items-center justify-between gap-1">
                  <div className="flex items-center gap-1 min-w-0">
                    <span className="font-bold text-[var(--wasat-text)] truncate">
                      {pol.policy_key}
                    </span>
                    <span className={`text-[9px] px-1.5 py-0.5 rounded-full font-bold shrink-0 ${badge.cls}`}>
                      {badge.label}
                    </span>
                  </div>
                  <div className="flex items-center gap-1 shrink-0">
                    <button
                      type="button"
                      disabled={busy}
                      title="點擊切換啟用／停用"
                      onClick={() =>
                        void runAction(async () => {
                          await consolidationApi.updatePolicy(pol.id, { active: !pol.active });
                        })
                      }
                      className={`px-1.5 py-0.5 rounded-md text-[9px] font-bold whitespace-nowrap ${
                        pol.active
                          ? "bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F]"
                          : "bg-[var(--wasat-surface-muted)] text-[var(--wasat-text-muted)]"
                      }`}
                    >
                      {pol.active ? "● 啟用中" : "○ 已停用"}
                    </button>
                    <button
                      type="button"
                      title="編輯相處策略"
                      onClick={() => {
                        setEditingPol(pol);
                        setModalMode("edit");
                      }}
                      className="p-0.5 text-[var(--wasat-text-muted)] hover:text-[#D97757] dark:hover:text-[#E88D6D]"
                    >
                      <Pencil className="w-3 h-3" />
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => {
                        if (window.confirm(`確定刪除相處策略「${pol.policy_key}」？`)) {
                          void runAction(async () => {
                            await consolidationApi.deletePolicy(pol.id);
                          });
                        }
                      }}
                      className="p-0.5 text-[var(--wasat-text-muted)] hover:text-rose-500"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </div>
                </div>
                <p className="text-[var(--wasat-text-muted)] leading-snug whitespace-pre-wrap">
                  {pol.instruction}
                </p>
              </div>
            );
          })
        )}
      </div>

      <MemoryEditModal
        open={modalMode !== "closed"}
        title={modalMode === "edit" ? "編輯相處策略" : `新增「${activePersonaName}」專屬相處策略`}
        subtitle="手動儲存後將標記為「手動鎖定」，不會被夜間做夢覆寫"
        fields={modalFields}
        contentLabel="相處指導內容"
        contentValue={modalMode === "edit" && editingPol ? editingPol.instruction : ""}
        contentPlaceholder="請描述希望夥伴怎麼對待你、語氣風格或相處界限..."
        submitLabel={modalMode === "edit" ? "更新策略" : "新增策略"}
        busy={busy}
        onClose={() => setModalMode("closed")}
        onSave={async ({ fields, content }) => {
          const cat = (fields.category || "style") as PolicyCategory;
          if (modalMode === "edit" && editingPol) {
            await runAction(async () => {
              await consolidationApi.updatePolicy(editingPol.id, {
                category: cat,
                instruction: content,
              });
            });
          } else {
            await runAction(async () => {
              await consolidationApi.createPolicy({
                policy_key: (fields.policy_key || "").trim(),
                category: cat,
                instruction: content,
                persona_id: activePersona?.id ?? null,
              });
            });
          }
          setModalMode("closed");
        }}
      />

      <MemoryPeopleList people={people} busy={busy} onRunAction={runAction} />
    </div>
  );
};
