import React, { useState } from "react";
import { Pencil, Plus, Trash2, Users } from "lucide-react";
import { consolidationApi, type PersonEntityItem } from "@/api/consolidation";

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
  const [adding, setAdding] = useState(false);
  const [newName, setNewName] = useState("");
  const [newRel, setNewRel] = useState("");
  const [newSummary, setNewSummary] = useState("");
  const [editId, setEditId] = useState<number | null>(null);
  const [editName, setEditName] = useState("");
  const [editRel, setEditRel] = useState("");
  const [editSummary, setEditSummary] = useState("");

  return (
    <div className="space-y-1.5 pt-1 border-t border-slate-200/70 dark:border-slate-800">
      <div className="flex items-center justify-between">
        <span className="text-[11px] font-bold text-slate-700 dark:text-slate-200 flex items-center gap-1">
          <Users className="w-3.5 h-3.5 text-sky-500" />
          人物與關係 ({people.length})
        </span>
        <button
          type="button"
          onClick={() => setAdding((v) => !v)}
          className="text-[10px] px-1.5 py-0.5 rounded-lg bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-300 font-semibold flex items-center gap-0.5"
        >
          <Plus className="w-3 h-3" /> 新增
        </button>
      </div>

      {adding && (
        <div className="p-2 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 space-y-1.5">
          <div className="flex gap-1">
            <input
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="姓名 / 稱呼"
              className="flex-1 px-2 py-1 text-[11px] rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
            />
            <input
              value={newRel}
              onChange={(e) => setNewRel(e.target.value)}
              placeholder="關係"
              className="w-20 px-2 py-1 text-[11px] rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
            />
          </div>
          <input
            value={newSummary}
            onChange={(e) => setNewSummary(e.target.value)}
            placeholder="簡短備註摘要..."
            className="w-full px-2 py-1 text-[11px] rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
          />
          <div className="flex justify-end gap-1">
            <button type="button" onClick={() => setAdding(false)} className="px-2 py-0.5 text-[10px] text-slate-500">
              取消
            </button>
            <button
              type="button"
              disabled={busy || !newName.trim()}
              onClick={() =>
                void onRunAction(async () => {
                  await consolidationApi.createPerson({
                    name: newName.trim(),
                    relationship: newRel.trim(),
                    summary: newSummary.trim(),
                  });
                  setNewName("");
                  setNewRel("");
                  setNewSummary("");
                  setAdding(false);
                })
              }
              className="px-2 py-0.5 text-[10px] rounded-lg bg-indigo-600 text-white font-semibold disabled:opacity-50"
            >
              儲存
            </button>
          </div>
        </div>
      )}

      {people.length === 0 ? (
        <p className="text-[10px] text-slate-400 text-center py-2">尚無人物檔案。</p>
      ) : (
        people.map((p) => {
          const badge = sourceBadge(p.source);
          const isEditing = editId === p.id;
          return (
            <div
              key={p.id}
              className="p-2 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/70 text-[11px] space-y-1"
            >
              {isEditing ? (
                <div className="space-y-1">
                  <div className="flex gap-1">
                    <input
                      value={editName}
                      onChange={(e) => setEditName(e.target.value)}
                      className="flex-1 px-1.5 py-0.5 text-[11px] rounded border border-indigo-400 bg-white dark:bg-slate-900"
                    />
                    <input
                      value={editRel}
                      onChange={(e) => setEditRel(e.target.value)}
                      placeholder="關係"
                      className="w-20 px-1.5 py-0.5 text-[11px] rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
                    />
                  </div>
                  <input
                    value={editSummary}
                    onChange={(e) => setEditSummary(e.target.value)}
                    placeholder="摘要"
                    className="w-full px-1.5 py-0.5 text-[11px] rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
                  />
                  <div className="flex justify-end gap-1">
                    <button type="button" onClick={() => setEditId(null)} className="px-1.5 py-0.5 text-[10px] text-slate-400">
                      取消
                    </button>
                    <button
                      type="button"
                      disabled={busy || !editName.trim()}
                      onClick={() =>
                        void onRunAction(async () => {
                          await consolidationApi.updatePerson(p.id, {
                            name: editName.trim(),
                            relationship: editRel.trim(),
                            summary: editSummary.trim(),
                          });
                          setEditId(null);
                        })
                      }
                      className="px-2 py-0.5 text-[10px] rounded bg-indigo-600 text-white"
                    >
                      更新
                    </button>
                  </div>
                </div>
              ) : (
                <>
                  <div className="flex items-center justify-between gap-1">
                    <div className="flex items-center gap-1 min-w-0">
                      <span className="font-bold text-slate-800 dark:text-slate-100 truncate">{p.name}</span>
                      {p.relationship && <span className="text-[10px] text-slate-400 truncate">({p.relationship})</span>}
                      <span className={`text-[9px] px-1.5 py-0.5 rounded-full font-bold shrink-0 ${badge.cls}`}>{badge.label}</span>
                    </div>
                    <div className="flex items-center gap-0.5 shrink-0">
                      <button
                        type="button"
                        onClick={() => {
                          setEditId(p.id);
                          setEditName(p.name);
                          setEditRel(p.relationship);
                          setEditSummary(p.summary);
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
                  {p.summary && <p className="text-slate-600 dark:text-slate-300 leading-snug">{p.summary}</p>}
                </>
              )}
            </div>
          );
        })
      )}
    </div>
  );
};
