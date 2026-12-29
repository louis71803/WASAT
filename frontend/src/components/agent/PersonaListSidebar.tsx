import React from "react";
import { Plus, Sparkles } from "lucide-react";
import type { PersonaResponse } from "@/api/agent";

interface Props {
  personas: PersonaResponse[];
  selectedId: number | "new" | null;
  onStartNew: () => void;
  onSelect: (persona: PersonaResponse) => void;
  onImportTwins?: () => Promise<void>;
  importingTwins?: boolean;
  importFeedback?: string | null;
}

const formatPackTag = (packId?: string | null): string => {
  const clean = (packId ?? "").trim();
  if (!clean) return "";
  const parts = clean.split("/");
  return parts[parts.length - 1].replace(/\.iki$/i, "") || clean;
};

export const PersonaListSidebar: React.FC<Props> = ({
  personas,
  selectedId,
  onStartNew,
  onSelect,
  onImportTwins,
  importingTwins = false,
  importFeedback = null,
}) => {
  return (
    <div className="w-60 border-r border-dashed border-[var(--wasat-border)] p-3 space-y-2 overflow-y-auto bg-[var(--wasat-surface-muted)]/45 flex flex-col shrink-0">
      <button
        type="button"
        onClick={onStartNew}
        className="w-full py-2 px-3 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white text-xs font-bold flex items-center justify-center gap-1.5 shadow-sm transition-colors"
      >
        <Plus className="w-3.5 h-3.5" />
        <span>新增人設</span>
      </button>

      {onImportTwins && (
        <div className="space-y-1">
          <button
            type="button"
            disabled={importingTwins}
            onClick={() => void onImportTwins()}
            className="w-full py-1.5 px-2.5 rounded-xl border border-dashed border-[#D97757]/45 bg-[var(--wasat-surface)]/85 hover:bg-[var(--wasat-accent-soft)] text-[#B85738] dark:text-[#F0AD93] text-[11px] font-bold flex items-center justify-center gap-1.5 transition-colors disabled:opacity-50"
          >
            <Sparkles className="w-3.5 h-3.5 shrink-0" />
            <span>{importingTwins ? "匯入中..." : "匯入官方雙胞胎"}</span>
          </button>
          {importFeedback && (
            <p className="text-[10px] leading-snug text-[#4F8A6E] dark:text-[#6EB08F] font-semibold px-1">
              {importFeedback}
            </p>
          )}
        </div>
      )}

      <span className="text-[10px] font-bold text-[var(--wasat-text-muted)] uppercase tracking-wider px-2 block pt-1">
        人設清單 ({personas.length})
      </span>

      <div className="space-y-1 flex-1 overflow-y-auto pr-0.5">
        {personas.map((p) => {
          const packTag = formatPackTag(p.avatar_pack_id);
          return (
            <button
              key={p.id}
              type="button"
              onClick={() => onSelect(p)}
              className={`w-full text-left p-2.5 rounded-xl text-xs font-semibold transition-all space-y-1 ${
                selectedId === p.id
                  ? "bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D] border border-[#D97757]/35 shadow-sm"
                  : "text-[var(--wasat-text-muted)] hover:bg-[var(--wasat-surface)]/80 border border-transparent"
              }`}
            >
              <div className="flex items-center justify-between gap-1.5">
                <span className="truncate">{p.name}</span>
                {p.is_active && (
                  <span className="text-[9px] px-1.5 py-0.5 rounded-full bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F] font-bold shrink-0">
                    啟用中
                  </span>
                )}
              </div>
              {packTag && (
                <div className="text-[10px] font-medium text-[var(--wasat-text-muted)] truncate">
                  🎭 {packTag}
                </div>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
};
