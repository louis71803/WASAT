import React, { useState } from "react";
import { Check, HeartHandshake, Pencil, Plus, Trash2, X } from "lucide-react";
import {
  consolidationApi,
  type PersonEntityItem,
  type PolicyCategory,
  type RelationshipPolicyItem,
} from "@/api/consolidation";
import { MemoryPeopleList } from "./MemoryPeopleList";

interface Props {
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
    ? { label: "手動鎖定", cls: "bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300" }
    : { label: "做夢演化", cls: "bg-violet-100 text-violet-700 dark:bg-violet-950/70 dark:text-violet-300" };

export const MemoryEntitiesSection: React.FC<Props> = ({ people, policies, onChanged }) => {
  const [addingPolicy, setAddingPolicy] = useState(false);
  const [newPolKey, setNewPolKey] = useState("");
  const [newPolCat, setNewPolCat] = useState<PolicyCategory>("style");
  const [newPolInstr, setNewPolInstr] = useState("");
  const [editPolId, setEditPolId] = useState<number | null>(null);
  const [editPolInstr, setEditPolInstr] = useState("");
  const [busy, setBusy] = useState(false);
  const [errMsg, setErrMsg] = useState<string | null>(null);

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

  return (
    <div className="space-y-3">
      {errMsg && (
        <div className="p-2 rounded-lg bg-rose-50 dark:bg-rose-950/50 text-rose-600 dark:text-rose-300 text-[10px]">
          {errMsg}
        </div>
      )}

      {/* Relationship Policies */}
      <div className="space-y-1.5">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-bold text-slate-700 dark:text-slate-200 flex items-center gap-1">
            <HeartHandshake className="w-3.5 h-3.5 text-pink-500" />
            相處策略 ({policies.length})
          </span>
          <button
            type="button"
            onClick={() => setAddingPolicy((v) => !v)}
            className="text-[10px] px-1.5 py-0.5 rounded-lg bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-300 font-semibold flex items-center gap-0.5"
          >
            <Plus className="w-3 h-3" /> 新增
          </button>
        </div>

        {addingPolicy && (
          <div className="p-2 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 space-y-1.5">
            <div className="flex gap-1">
              <input
                value={newPolKey}
                onChange={(e) => setNewPolKey(e.target.value)}
                placeholder="規則代號 (如 concise_reply)"
                className="flex-1 px-2 py-1 text-[11px] rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
              />
              <select
                value={newPolCat}
                onChange={(e) => setNewPolCat(e.target.value as PolicyCategory)}
                className="px-1.5 py-1 text-[11px] rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
              >
                {POLICY_CATEGORIES.map((c) => (
                  <option key={c.value} value={c.value}>{c.label}</option>
                ))}
              </select>
            </div>
            <input
              value={newPolInstr}
              onChange={(e) => setNewPolInstr(e.target.value)}
              placeholder="希望夥伴怎麼對待你..."
              className="w-full px-2 py-1 text-[11px] rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
            />
            <div className="flex justify-end gap-1">
              <button type="button" onClick={() => setAddingPolicy(false)} className="px-2 py-0.5 text-[10px] text-slate-500">取消</button>
              <button
                type="button"
                disabled={busy || !newPolKey.trim() || !newPolInstr.trim()}
                onClick={() =>
                  void runAction(async () => {
                    await consolidationApi.createPolicy({
                      policy_key: newPolKey.trim(),
                      category: newPolCat,
                      instruction: newPolInstr.trim(),
                    });
                    setNewPolKey("");
                    setNewPolInstr("");
                    setAddingPolicy(false);
                  })
                }
                className="px-2 py-0.5 text-[10px] rounded-lg bg-indigo-600 text-white font-semibold disabled:opacity-50"
              >
                儲存
              </button>
            </div>
          </div>
        )}

        {policies.length === 0 ? (
          <p className="text-[10px] text-slate-400 text-center py-2">尚無相處策略，做夢或手動新增後會顯示於此。</p>
        ) : (
          policies.map((pol) => {
            const badge = sourceBadge(pol.source);
            const isEditing = editPolId === pol.id;
            return (
              <div
                key={pol.id}
                className={`p-2 rounded-xl border text-[11px] space-y-1 ${
                  pol.active
                    ? "bg-slate-50 dark:bg-slate-800/60 border-slate-200 dark:border-slate-700/70"
                    : "bg-slate-100/60 dark:bg-slate-900/40 border-slate-200/50 dark:border-slate-800 opacity-65"
                }`}
              >
                <div className="flex items-center justify-between gap-1">
                  <div className="flex items-center gap-1 min-w-0">
                    <span className="font-bold text-slate-700 dark:text-slate-200 truncate">{pol.policy_key}</span>
                    <span className={`text-[9px] px-1.5 py-0.5 rounded-full font-bold shrink-0 ${badge.cls}`}>{badge.label}</span>
                  </div>
                  <div className="flex items-center gap-1 shrink-0">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void runAction(async () => { await consolidationApi.updatePolicy(pol.id, { active: !pol.active }); })}
                      className={`px-1.5 py-0.5 rounded-md text-[9px] font-bold ${
                        pol.active
                          ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300"
                          : "bg-slate-200 text-slate-500 dark:bg-slate-700"
                      }`}
                    >
                      {pol.active ? "啟用" : "停用"}
                    </button>
                    <button type="button" onClick={() => { setEditPolId(pol.id); setEditPolInstr(pol.instruction); }} className="p-0.5 text-slate-400 hover:text-indigo-500">
                      <Pencil className="w-3 h-3" />
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => {
                        if (window.confirm(`確定刪除相處策略「${pol.policy_key}」？`)) {
                          void runAction(async () => { await consolidationApi.deletePolicy(pol.id); });
                        }
                      }}
                      className="p-0.5 text-slate-400 hover:text-rose-500"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </div>
                </div>
                {isEditing ? (
                  <div className="flex gap-1 pt-0.5">
                    <input
                      value={editPolInstr}
                      onChange={(e) => setEditPolInstr(e.target.value)}
                      className="flex-1 px-2 py-0.5 text-[11px] rounded border border-indigo-400 bg-white dark:bg-slate-900"
                    />
                    <button
                      type="button"
                      disabled={busy || !editPolInstr.trim()}
                      onClick={() =>
                        void runAction(async () => {
                          await consolidationApi.updatePolicy(pol.id, { instruction: editPolInstr.trim() });
                          setEditPolId(null);
                        })
                      }
                      className="p-1 rounded bg-indigo-600 text-white"
                    >
                      <Check className="w-3 h-3" />
                    </button>
                    <button type="button" onClick={() => setEditPolId(null)} className="p-1 text-slate-400">
                      <X className="w-3 h-3" />
                    </button>
                  </div>
                ) : (
                  <p className="text-slate-600 dark:text-slate-300 leading-snug">{pol.instruction}</p>
                )}
              </div>
            );
          })
        )}
      </div>

      <MemoryPeopleList people={people} busy={busy} onRunAction={runAction} />
    </div>
  );
};
