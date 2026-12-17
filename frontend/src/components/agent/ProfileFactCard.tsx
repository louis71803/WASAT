import React, { useMemo, useState } from "react";
import { Pencil, Trash2 } from "lucide-react";
import type { ProfileFactResponse } from "@/api/agent";
import { MemoryEditModal, type MemoryEditField } from "@/components/memory/MemoryEditModal";

interface Props {
  fact: ProfileFactResponse;
  onUpdate: (factId: number, factValue: string, category?: string) => Promise<void>;
  onDelete: (factId: number, factKey: string) => Promise<void>;
}

export const ProfileFactCard: React.FC<Props> = ({ fact, onUpdate, onDelete }) => {
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);

  const modalFields = useMemo<MemoryEditField[]>(
    () => [
      {
        name: "category",
        label: "記憶分類",
        value: fact.category,
        placeholder: "例如 preference / habit / proactive",
      },
      {
        name: "fact_key",
        label: "鍵名 (Key)",
        value: fact.fact_key,
        readOnly: true,
      },
    ],
    [fact.category, fact.fact_key]
  );

  return (
    <div className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/60 group">
      <div className="flex items-center justify-between text-[10px] text-slate-400 mb-1 gap-1">
        <span className="font-bold text-indigo-600 dark:text-indigo-400 uppercase truncate">
          {fact.category}
        </span>
        <div className="flex items-center gap-1 shrink-0">
          <span className="truncate max-w-[95px]" title={fact.fact_key}>
            {fact.fact_key}
          </span>
          <div className="flex items-center gap-0.5 opacity-0 group-hover:opacity-100 transition-opacity">
            <button
              type="button"
              title="編輯此記憶"
              onClick={() => setEditing(true)}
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
        </div>
      </div>

      <div className="font-semibold text-slate-800 dark:text-slate-200 text-xs break-words whitespace-pre-wrap">
        {fact.fact_value}
      </div>
      {fact.previous_value && (
        <div className="text-[10px] text-slate-400 mt-1 line-through break-words">
          舊值: {fact.previous_value}
        </div>
      )}

      <MemoryEditModal
        open={editing}
        title="編輯 L1 用戶畫像記憶"
        subtitle={`鍵名：${fact.fact_key}`}
        fields={modalFields}
        contentLabel="記憶內容"
        contentValue={fact.fact_value}
        contentPlaceholder="輸入這筆長期記憶或偏好內容..."
        submitLabel="儲存記憶"
        busy={busy}
        onClose={() => setEditing(false)}
        onSave={async ({ fields, content }) => {
          setBusy(true);
          try {
            const nextCat = (fields.category || "").trim() || fact.category;
            await onUpdate(fact.id, content, nextCat);
            setEditing(false);
          } finally {
            setBusy(false);
          }
        }}
      />
    </div>
  );
};
