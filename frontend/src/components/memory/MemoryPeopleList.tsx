import React, { useMemo, useState } from "react";
import { Pencil, Plus, Trash2, Users } from "lucide-react";
import { consolidationApi, type PersonEntityItem } from "@/api/consolidation";
import { MemoryEditModal, type MemoryEditField } from "./MemoryEditModal";

interface Props {
  people: PersonEntityItem[];
  busy: boolean;
  onRunAction: (fn: () => Promise<void>) => Promise<void>;
}

const sourceBadge = (source: string) =>
  source === "user_explicit"
    ? { label: "手動鎖定", cls: "bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300" }
    : { label: "做夢演化", cls: "bg-violet-100 text-violet-700 dark:bg-violet-950/70 dark:text-violet-300" };

export const MemoryPeopleList: React.FC<Props> = ({ people, busy, onRunAction }) => {
  const [modalMode, setModalMode] = useState<"closed" | "add" | "edit">("closed");
  const [editingPerson, setEditingPerson] = useState<PersonEntityItem | null>(null);

  const modalFields = useMemo<MemoryEditField[]>(() => {
    const target = modalMode === "edit" ? editingPerson : null;
    return [
      {
        name: "name",
        label: "姓名 / 稱呼",
        value: target?.name ?? "",
        placeholder: "例如 小明、主管 Alex",
        required: true,
      },
      {
        name: "relationship",
        label: "關係",
        value: target?.relationship ?? "",
        placeholder: "例如 朋友、同事、家人",
      },
    ];
  }, [modalMode, editingPerson]);

  return (
    <div className="space-y-1.5 pt-1 border-t border-slate-200/70 dark:border-slate-800">
      <div className="flex items-center justify-between">
        <span className="text-[11px] font-bold text-slate-700 dark:text-slate-200 flex items-center gap-1">
          <Users className="w-3.5 h-3.5 text-sky-500" />
          人物與關係 ({people.length})
        </span>
        <button
          type="button"
          onClick={() => {
            setEditingPerson(null);
            setModalMode("add");
          }}
          className="text-[10px] px-1.5 py-0.5 rounded-lg bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-300 font-semibold flex items-center gap-0.5"
        >
          <Plus className="w-3 h-3" /> 新增
        </button>
      </div>

      {people.length === 0 ? (
        <p className="text-[10px] text-slate-400 text-center py-2">尚無人物檔案。</p>
      ) : (
        people.map((p) => {
          const badge = sourceBadge(p.source);
          return (
            <div
              key={p.id}
              className="p-2 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/70 text-[11px] space-y-1"
            >
              <div className="flex items-center justify-between gap-1">
                <div className="flex items-center gap-1 min-w-0">
                  <span className="font-bold text-slate-800 dark:text-slate-100 truncate">
                    {p.name}
                  </span>
                  {p.relationship && (
                    <span className="text-[10px] text-slate-400 truncate">({p.relationship})</span>
                  )}
                  <span className={`text-[9px] px-1.5 py-0.5 rounded-full font-bold shrink-0 ${badge.cls}`}>
                    {badge.label}
                  </span>
                </div>
                <div className="flex items-center gap-0.5 shrink-0">
                  <button
                    type="button"
                    title="編輯人物檔案"
                    onClick={() => {
                      setEditingPerson(p);
                      setModalMode("edit");
                    }}
                    className="p-0.5 text-slate-400 hover:text-indigo-500"
                  >
                    <Pencil className="w-3 h-3" />
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => {
                      if (window.confirm(`確定刪除人物「${p.name}」？`)) {
                        void onRunAction(async () => {
                          await consolidationApi.deletePerson(p.id);
                        });
                      }
                    }}
                    className="p-0.5 text-slate-400 hover:text-rose-500"
                  >
                    <Trash2 className="w-3 h-3" />
                  </button>
                </div>
              </div>
              {p.summary && (
                <p className="text-slate-600 dark:text-slate-300 leading-snug whitespace-pre-wrap">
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
      />
    </div>
  );
};
