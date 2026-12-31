import React, { useMemo, useState } from "react";
import { Plus, Users } from "lucide-react";
import { consolidationApi, type PersonEntityItem } from "@/api/consolidation";
import { MemoryEditModal, type MemoryEditField } from "./MemoryEditModal";

interface Props {
  people: PersonEntityItem[];
  busy: boolean;
  onRunAction: (fn: () => Promise<void>) => Promise<void>;
}

const sourceBadge = (source: string) =>
  source === "user_explicit"
    ? { label: "手動鎖定", cls: "bg-[#D97757]/15 text-[#B8593B] dark:bg-[#E88D6D]/20 dark:text-[#F0AD93]" }
    : { label: "自動學習", cls: "bg-[#4F8A6E]/[0.12] text-[#4F8A6E] dark:bg-[#6EB08F]/[0.18] dark:text-[#6EB08F]" };

export const MemoryPeopleList: React.FC<Props> = ({ people, busy, onRunAction }) => {
  const [modalMode, setModalMode] = useState<"closed" | "add" | "edit">("closed");
  const [editingPerson, setEditingPerson] = useState<PersonEntityItem | null>(null);

  const modalFields = useMemo<MemoryEditField[]>(() => {
    const target = modalMode === "edit" ? editingPerson : null;
    return [
      { name: "name", label: "姓名 / 稱呼", value: target?.name ?? "", placeholder: "例如 小明、主管 Alex", required: true },
      { name: "relationship", label: "關係", value: target?.relationship ?? "", placeholder: "例如 朋友、同事、家人" },
    ];
  }, [modalMode, editingPerson]);

  return (
    <div className="space-y-1.5 pt-2 border-t border-[#E6DCCE] dark:border-[#342F2A]">
      <div className="flex items-center justify-between gap-1">
        <span className="text-[11px] font-bold text-[var(--wasat-text)] flex items-center gap-1">
          <Users className="w-3.5 h-3.5 text-[#4F8A6E] dark:text-[#6EB08F]" />
          人物與關係 ({people.length})
          <span className="text-[9px] font-semibold px-1.5 py-0.5 rounded-full bg-[#4F8A6E]/[0.12] text-[#4F8A6E] dark:text-[#6EB08F]">
            全夥伴共用
          </span>
        </span>
        <button
          type="button"
          onClick={() => {
            setEditingPerson(null);
            setModalMode("add");
          }}
          className="text-[10px] px-1.5 py-0.5 rounded-lg bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D] font-semibold flex items-center gap-0.5"
        >
          <Plus className="w-3 h-3" /> 新增
        </button>
      </div>

      {people.length === 0 ? (
        <p className="text-[10px] text-[var(--wasat-text-muted)] text-center py-2">尚無人物檔案。</p>
      ) : (
        people.map((p) => {
          const badge = sourceBadge(p.source);
          return (
            <div
              key={p.id}
              role="button"
              tabIndex={0}
              title="點擊編輯或刪除此人物檔案"
              onClick={() => {
                setEditingPerson(p);
                setModalMode("edit");
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  setEditingPerson(p);
                  setModalMode("edit");
                }
              }}
              className="p-2.5 rounded-xl bg-[#FAF6F0] dark:bg-[#26221F] border border-[#E6DCCE] dark:border-[#342F2A] hover:border-[#D97757]/55 cursor-pointer transition-colors text-[11px] space-y-1"
            >
              <div className="flex items-center justify-between gap-1">
                <div className="flex items-center gap-1 min-w-0">
                  <span className="font-bold text-[var(--wasat-text)] truncate">{p.name}</span>
                  {p.relationship && (
                    <span className="text-[10px] text-[var(--wasat-text-muted)] truncate">
                      ({p.relationship})
                    </span>
                  )}
                </div>
                <span className={`text-[9px] px-1.5 py-0.5 rounded-full font-bold shrink-0 ${badge.cls}`}>
                  {badge.label}
                </span>
              </div>
              {p.summary && (
                <p className="text-[var(--wasat-text-muted)] leading-snug whitespace-pre-wrap">
                  {p.summary}
                </p>
              )}
            </div>
          );
        })
      )}

      <MemoryEditModal
        open={modalMode !== "closed"}
        title={modalMode === "edit" ? "編輯人物檔案" : "新增人物檔案"}
        subtitle="記錄人物關係與重要背景，手動儲存後將鎖定保護"
        fields={modalFields}
        contentLabel="人物摘要與備註"
        contentValue={modalMode === "edit" && editingPerson ? editingPerson.summary : ""}
        contentPlaceholder="輸入相關互動背景、偏好或注意事項..."
        contentRequired={false}
        submitLabel={modalMode === "edit" ? "更新人物" : "新增人物"}
        busy={busy}
        onClose={() => setModalMode("closed")}
        onSave={async ({ fields, content }) => {
          const payload = {
            name: (fields.name || "").trim(),
            relationship: (fields.relationship || "").trim(),
            summary: content,
          };
          if (modalMode === "edit" && editingPerson) {
            await onRunAction(async () => {
              await consolidationApi.updatePerson(editingPerson.id, payload);
            });
          } else {
            await onRunAction(async () => {
              await consolidationApi.createPerson(payload);
            });
          }
          setModalMode("closed");
        }}
        onDelete={
          modalMode === "edit" && editingPerson
            ? async () => {
                await onRunAction(async () => {
                  await consolidationApi.deletePerson(editingPerson.id);
                });
              }
            : undefined
        }
      />
    </div>
  );
};
