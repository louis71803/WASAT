import React, { useState } from "react";
import { Archive, ChevronDown, ChevronRight } from "lucide-react";
import type { HabitResponse } from "@/api/habits";

interface ArchivedHabitsShelfProps {
  habits: HabitResponse[];
  onOpenDetail: (habit: HabitResponse) => void;
  onRestore: (habit: HabitResponse) => void;
}

export const ArchivedHabitsShelf: React.FC<ArchivedHabitsShelfProps> = ({
  habits,
  onOpenDetail,
  onRestore,
}) => {
  const [expanded, setExpanded] = useState(false);
  if (habits.length === 0) return null;

  return (
    <div className="space-y-2.5 pt-2">
      <button
        type="button"
        onClick={() => setExpanded((p) => !p)}
        className="flex items-center gap-2 px-1 text-xs font-extrabold text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] transition"
      >
        {expanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
        <Archive className="w-3.5 h-3.5" />
        <span>📦 已完讀／封存習慣 ({habits.length})</span>
      </button>

      {expanded && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
          {habits.map((h) => (
            <div
              key={h.id}
              onClick={() => onOpenDetail(h)}
              className="p-3.5 rounded-2xl border border-dashed border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/30 hover:border-[#4F8A6E]/50 cursor-pointer flex items-center justify-between gap-2 text-xs transition"
            >
              <div className="flex items-center gap-2.5 min-w-0">
                <span className="text-lg">{h.icon}</span>
                <div className="min-w-0">
                  <div className="font-bold text-[var(--wasat-text)] truncate">{h.name}</div>
                  <div className="text-[10px] font-mono text-[var(--wasat-text-muted)]">
                    累計 {h.total_progress ?? 0}
                    {h.total_target ? ` / ${h.total_target}` : ""} {h.unit}
                    {h.completed_at ? ` · 完讀 ${h.completed_at.slice(0, 10)}` : ""}
                  </div>
                </div>
              </div>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  onRestore(h);
                }}
                className="px-2 py-1 rounded-lg border border-[var(--wasat-border)] text-[11px] font-semibold text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] shrink-0"
              >
                恢復
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
