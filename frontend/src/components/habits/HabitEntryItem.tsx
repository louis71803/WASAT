import React, { useState } from "react";
import { Check, Pencil, Trash2 } from "lucide-react";
import type { HabitEntryResponse, HabitEntryUpdate } from "@/api/habitEntries";
import { SimpleMarkdown } from "@/components/common/SimpleMarkdown";

interface HabitEntryItemProps {
  entry: HabitEntryResponse;
  unit: string;
  onUpdate: (entryId: number, patch: HabitEntryUpdate) => Promise<void>;
  onDelete: (entryId: number) => Promise<void>;
}

export const HabitEntryItem: React.FC<HabitEntryItemProps> = ({
  entry,
  unit,
  onUpdate,
  onDelete,
}) => {
  const [editing, setEditing] = useState(false);
  const [amount, setAmount] = useState(String(entry.amount));
  const [summary, setSummary] = useState(entry.summary);
  const [content, setContent] = useState(entry.content_md);
  const [confirmDel, setConfirmDel] = useState(false);
  const [busy, setBusy] = useState(false);

  const metricPairs = Object.entries(entry.metrics || {});

  const startEdit = () => {
    setAmount(String(entry.amount));
    setSummary(entry.summary);
    setContent(entry.content_md);
    setConfirmDel(false);
    setEditing(true);
  };

  const handleSave = async () => {
    setBusy(true);
    try {
      await onUpdate(entry.id, {
        amount: Math.max(0, Number(amount) || 0),
        summary: summary.trim(),
        content_md: content.trim(),
      });
      setEditing(false);
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async () => {
    setBusy(true);
    try {
      await onDelete(entry.id);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="p-3.5 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/25 space-y-2">
      {editing ? (
        <div className="space-y-2">
          <div className="grid grid-cols-3 gap-2">
            <input
              type="number"
              step="any"
              min={0}
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              className="px-2.5 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] font-mono text-[var(--wasat-text)]"
            />
            <input
              type="text"
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              placeholder="一句話重點"
              className="col-span-2 px-2.5 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] text-[var(--wasat-text)]"
            />
          </div>
          <textarea
            rows={3}
            value={content}
            onChange={(e) => setContent(e.target.value)}
            className="w-full px-2.5 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] text-[var(--wasat-text)] resize-none"
          />
          <div className="flex justify-end gap-1.5">
            <button
              type="button"
              onClick={() => setEditing(false)}
              className="px-2.5 py-1 rounded-lg border border-[var(--wasat-border)] text-[var(--wasat-text-muted)]"
            >
              取消
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleSave()}
              className="flex items-center gap-1 px-3 py-1 rounded-lg bg-[#4F8A6E] text-white font-bold disabled:opacity-50"
            >
              <Check className="w-3 h-3" />
              <span>儲存</span>
            </button>
          </div>
        </div>
      ) : (
        <>
          <div className="flex items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="font-mono font-bold text-[var(--wasat-text-muted)]">{entry.log_date}</span>
              <span className="px-2 py-0.5 rounded-lg bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F] font-mono font-bold">
                +{entry.amount} {unit}
              </span>
              <span className="px-1.5 py-0.5 rounded bg-[var(--wasat-surface)] border border-[var(--wasat-border)] text-[10px] text-[var(--wasat-text-muted)]">
                {entry.source}
              </span>
            </div>
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={startEdit}
                title="編輯筆記"
                className="p-1 rounded-lg text-[var(--wasat-text-muted)] hover:text-[#D97757]"
              >
                <Pencil className="w-3.5 h-3.5" />
              </button>
              {confirmDel ? (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void handleDelete()}
                  className="px-2 py-0.5 rounded-lg bg-[#C4554D] text-white text-[10px] font-bold"
                >
                  確認刪
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => setConfirmDel(true)}
                  title="刪除筆記"
                  className="p-1 rounded-lg text-[var(--wasat-text-muted)] hover:text-[#C4554D]"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>

          {entry.summary && <p className="font-bold text-[var(--wasat-text)]">{entry.summary}</p>}
          {entry.content_md && (
            <SimpleMarkdown
              content={entry.content_md}
              className="space-y-1 text-[12px] leading-relaxed text-[var(--wasat-text)]/90"
            />
          )}
          {(metricPairs.length > 0 || entry.tags.length > 0) && (
            <div className="flex flex-wrap gap-1.5 pt-0.5">
              {metricPairs.map(([k, v]) => (
                <span
                  key={k}
                  className="px-2 py-0.5 rounded-md bg-[var(--wasat-surface)] border border-[var(--wasat-border)] font-mono text-[10px] text-[var(--wasat-text-muted)]"
                >
                  {k}: {String(v)}
                </span>
              ))}
              {entry.tags.map((t) => (
                <span
                  key={t}
                  className="px-2 py-0.5 rounded-full bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D] text-[10px] font-semibold"
                >
                  #{t}
                </span>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
};
