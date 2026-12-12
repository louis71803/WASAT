import React, { useState } from "react";
import { Pencil, Trash2, Check, X } from "lucide-react";
import type { ProfileFactResponse } from "@/api/agent";

interface Props {
  fact: ProfileFactResponse;
  onUpdate: (factId: number, factValue: string, category?: string) => Promise<void>;
  onDelete: (factId: number, factKey: string) => Promise<void>;
}

export const ProfileFactCard: React.FC<Props> = ({ fact, onUpdate, onDelete }) => {
  const [editing, setEditing] = useState(false);
  const [val, setVal] = useState(fact.fact_value);
  const [cat, setCat] = useState(fact.category);
  const [busy, setBusy] = useState(false);

  const handleSave = async () => {
    const trimmed = val.trim();
    if (!trimmed) return;
    setBusy(true);
    try {
      await onUpdate(fact.id, trimmed, cat.trim() || fact.category);
      setEditing(false);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/60 group">
      <div className="flex items-center justify-between text-[10px] text-slate-400 mb-1 gap-1">
        {editing ? (
          <input
            type="text"
            value={cat}
            onChange={(e) => setCat(e.target.value)}
            className="w-20 px-1.5 py-0.5 rounded bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-600 text-[10px] font-bold text-indigo-600 dark:text-indigo-400 uppercase"
          />
        ) : (
          <span className="font-bold text-indigo-600 dark:text-indigo-400 uppercase truncate">
            {fact.category}
          </span>
        )}
        <div className="flex items-center gap-1 shrink-0">
          <span className="truncate max-w-[95px]" title={fact.fact_key}>
            {fact.fact_key}
          </span>
          {!editing && (
            <div className="flex items-center gap-0.5 opacity-0 group-hover:opacity-100 transition-opacity">
              <button
                type="button"
                title="編輯此記憶"
                onClick={() => {
                  setVal(fact.fact_value);
                  setCat(fact.category);
                  setEditing(true);
                }}
                className="p-0.5 rounded text-slate-400 hover:text-indigo-600 dark:hover:text-indigo-400"
              >
                <Pencil className="w-3 h-3" />
              </button>
              <button
                type="button"
                title="刪除此記憶"
                onClick={() => onDelete(fact.id, fact.fact_key)}
                className="p-0.5 rounded text-slate-400 hover:text-rose-500"
              >
                <Trash2 className="w-3 h-3" />
              </button>
            </div>
          )}
        </div>
      </div>

      {editing ? (
        <div className="space-y-1.5 mt-1">
          <textarea
            rows={2}
            value={val}
            onChange={(e) => setVal(e.target.value)}
            className="w-full px-2 py-1 text-xs rounded-lg border border-indigo-400 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100 focus:outline-none"
          />
          <div className="flex justify-end gap-1">
            <button
              type="button"
              disabled={busy}
              onClick={() => setEditing(false)}
              className="px-2 py-0.5 rounded-md bg-slate-200 dark:bg-slate-700 text-slate-600 dark:text-slate-300 text-[10px] font-bold flex items-center gap-0.5"
            >
              <X className="w-3 h-3" /> 取消
            </button>
            <button
              type="button"
              disabled={busy || !val.trim()}
              onClick={handleSave}
              className="px-2 py-0.5 rounded-md bg-indigo-600 text-white text-[10px] font-bold flex items-center gap-0.5 disabled:opacity-50"
            >
              <Check className="w-3 h-3" /> 儲存
            </button>
          </div>
        </div>
      ) : (
        <>
          <div className="font-semibold text-slate-800 dark:text-slate-200 text-xs break-words">
            {fact.fact_value}
          </div>
          {fact.previous_value && (
            <div className="text-[10px] text-slate-400 mt-1 line-through break-words">
              舊值: {fact.previous_value}
            </div>
          )}
        </>
      )}
    </div>
  );
};
