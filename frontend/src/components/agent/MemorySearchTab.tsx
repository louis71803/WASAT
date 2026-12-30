import React, { useState } from "react";
import { ArrowUpRight, Loader2, Search } from "lucide-react";
import { agentApi, type MemorySearchHit } from "@/api/agent";

interface Props {
  onJumpToMessage?: (conversationId: number, messageId: number) => void;
  onJumpToDiary?: (diaryId: number) => void;
}

function cleanHitSnippet(raw: string): string {
  return raw.replace(/\|\|\|/g, " ").replace(/\s+/g, " ").trim();
}

export const MemorySearchTab: React.FC<Props> = ({
  onJumpToMessage,
  onJumpToDiary,
}) => {
  const [query, setQuery] = useState("");
  const [submittedQuery, setSubmittedQuery] = useState("");
  const [hits, setHits] = useState<MemorySearchHit[]>([]);
  const [searching, setSearching] = useState(false);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed || searching) return;
    setSearching(true);
    setSubmittedQuery(trimmed);
    try {
      const res = await agentApi.searchMemory(trimmed);
      setHits(res);
    } catch {
      setHits([]);
    } finally {
      setSearching(false);
    }
  };

  return (
    <div className="space-y-3 flex flex-col flex-1 min-h-0 text-xs">
      <form onSubmit={handleSearch} className="flex gap-1.5">
        <input
          type="text"
          disabled={searching}
          placeholder="搜尋對話、日記或夥伴名稱..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          className="flex-1 px-2.5 py-1.5 text-xs rounded-xl border border-[#E5DDD0] dark:border-[#342F2A] bg-[#F7F3EB] dark:bg-[#2A2622] text-[var(--wasat-text)] placeholder-[var(--wasat-text-muted)] focus:outline-none focus:border-[#D97757] disabled:opacity-65"
        />
        <button
          type="submit"
          disabled={searching || !query.trim()}
          aria-label="開始檢索記憶"
          className="px-2.5 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white disabled:opacity-50 transition-colors flex items-center justify-center shrink-0"
        >
          {searching ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Search className="w-3.5 h-3.5" />}
        </button>
      </form>

      <div className="flex-1 overflow-y-auto space-y-2 pr-1">
        {searching ? (
          <div className="space-y-2">
            <div className="flex items-center gap-2 px-2.5 py-2 rounded-xl bg-[var(--wasat-accent-soft)]/70 border border-[#D97757]/25 text-[11px] font-semibold text-[#A85337] dark:text-[#F0A88C]">
              <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" />
              <span>正在檢索對話與語意記憶...</span>
            </div>
            {[0, 1, 2].map((idx) => (
              <div
                key={idx}
                className="p-2.5 rounded-xl bg-[#FAF6F0] dark:bg-[#26221F] border border-[#E6DCCE] dark:border-[#342F2A] space-y-2 animate-pulse"
              >
                <div className="flex justify-between gap-2">
                  <div className="h-2.5 w-24 rounded bg-[#E6DCCE] dark:bg-[#3A342E]" />
                  <div className="h-2.5 w-14 rounded-full bg-[#E6DCCE] dark:bg-[#3A342E]" />
                </div>
                <div className="h-2.5 w-full rounded bg-[#EFE7DB] dark:bg-[#332D28]" />
                <div className="h-2.5 w-3/4 rounded bg-[#EFE7DB] dark:bg-[#332D28]" />
              </div>
            ))}
          </div>
        ) : submittedQuery && hits.length === 0 ? (
          <div className="p-5 text-center rounded-xl bg-[#FAF6F0]/80 dark:bg-[#26221F]/60 border border-[#E6DCCE] dark:border-[#342F2A] text-[11px] text-[var(--wasat-text-muted)]">
            找不到與「{submittedQuery}」相關的記憶
          </div>
        ) : (
          hits.map((h) => {
            const isDiary = h.source_type === "diary";
            const canJump = isDiary
              ? Boolean(onJumpToDiary)
              : Boolean(onJumpToMessage && h.conversation_id > 0);
            const srcBadge = isDiary ? "📓 日記" : "💬 對話";
            const pct = typeof h.similarity === "number" ? ` ${Math.round(h.similarity * 100)}%` : "";
            const matchLabel =
              h.match_type === "hybrid"
                ? `雙重命中${pct}`
                : h.match_type === "semantic"
                ? `語意${pct}`
                : "關鍵字";
            const badgeClass =
              h.match_type === "hybrid"
                ? "bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F]"
                : h.match_type === "semantic"
                ? "bg-[#D97757]/15 text-[#B8593B] dark:text-[#F0AD93]"
                : "bg-[var(--wasat-surface-muted)] text-[var(--wasat-text-muted)]";

            return (
              <button
                key={`${h.source_type ?? "message"}-${h.message_id}`}
                type="button"
                disabled={!canJump}
                onClick={() => {
                  if (isDiary) {
                    onJumpToDiary?.(h.message_id);
                  } else if (h.conversation_id > 0) {
                    onJumpToMessage?.(h.conversation_id, h.message_id);
                  }
                }}
                className="group w-full text-left p-2.5 rounded-xl bg-[#FAF6F0] dark:bg-[#26221F] border border-[#E6DCCE] dark:border-[#342F2A] hover:border-[#D97757]/55 transition-colors text-[11px] disabled:cursor-default"
              >
                <div className="flex flex-wrap items-center justify-between gap-1 mb-1">
                  <span className="text-[var(--wasat-text-muted)] text-[9px]">
                    {h.created_at.slice(0, 16)} · {h.role}
                  </span>
                  <span className={`text-[9px] px-1.5 py-0.5 rounded-full font-bold whitespace-nowrap ${badgeClass}`}>
                    {srcBadge} · {matchLabel}
                  </span>
                </div>
                {!isDiary && h.persona_name && (
                  <div className="text-[10px] font-semibold text-[#B8593B] dark:text-[#F0AD93] mb-0.5">
                    · 與 {h.persona_name} 的對話
                  </div>
                )}
                <div className="text-[var(--wasat-text)] line-clamp-3 leading-relaxed">
                  {cleanHitSnippet(h.content)}
                </div>
                {canJump && (
                  <div className="mt-1.5 flex items-center justify-end gap-0.5 text-[10px] font-semibold text-[#D97757] dark:text-[#E88D6D] opacity-0 group-hover:opacity-100 transition-opacity">
                    <span>前往查看</span>
                    <ArrowUpRight className="w-3 h-3" />
                  </div>
                )}
              </button>
            );
          })
        )}
      </div>
    </div>
  );
};
