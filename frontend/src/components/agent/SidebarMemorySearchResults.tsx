import React from "react";
import { ArrowUpRight, Loader2 } from "lucide-react";
import type { MemorySearchHit } from "@/api/agent";
import { prettifyQuoteSnippet } from "@/components/agent/replyQuoteParser";

interface Props {
  query: string;
  searching: boolean;
  hits: MemorySearchHit[];
  onJumpToMessage?: (conversationId: number, messageId: number) => void;
  onJumpToDiary?: (diaryId: number) => void;
}

function cleanHitSnippet(raw: string): string {
  const flat = raw.replace(/\|\|\|/g, " ").replace(/\s+/g, " ").trim();
  return prettifyQuoteSnippet(flat);
}

function formatRelativeTime(raw: string): string {
  const trimmed = (raw || "").trim();
  if (!trimmed) return "";
  const iso =
    trimmed.includes("T") || trimmed.endsWith("Z")
      ? trimmed
      : trimmed.length === 10
      ? `${trimmed}T00:00:00`
      : `${trimmed.replace(" ", "T")}Z`;
  const ts = Date.parse(iso);
  if (Number.isNaN(ts)) return trimmed.slice(0, 10);
  const diffMin = Math.floor((Date.now() - ts) / 60000);
  if (diffMin < 1) return "剛剛";
  if (diffMin < 60) return `${diffMin} 分鐘前`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr} 小時前`;
  const diffDay = Math.floor(diffHr / 24);
  if (diffDay === 1) return "昨天";
  if (diffDay < 7) return `${diffDay} 天前`;
  return trimmed.slice(5, 10);
}

export const SidebarMemorySearchResults: React.FC<Props> = ({
  query,
  searching,
  hits,
  onJumpToMessage,
  onJumpToDiary,
}) => {
  if (searching) {
    return (
      <div className="space-y-2 overflow-y-auto flex-1 pr-1">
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
              <div className="h-2.5 w-20 rounded bg-[#E6DCCE] dark:bg-[#3A342E]" />
              <div className="h-2.5 w-12 rounded-full bg-[#E6DCCE] dark:bg-[#3A342E]" />
            </div>
            <div className="h-2.5 w-full rounded bg-[#EFE7DB] dark:bg-[#332D28]" />
            <div className="h-2.5 w-3/4 rounded bg-[#EFE7DB] dark:bg-[#332D28]" />
          </div>
        ))}
      </div>
    );
  }

  if (hits.length === 0) {
    return (
      <div className="p-5 text-center rounded-xl bg-[#FAF6F0]/80 dark:bg-[#26221F]/60 border border-[#E6DCCE] dark:border-[#342F2A] text-[11px] text-[var(--wasat-text-muted)]">
        找不到與「{query}」相關的記憶
      </div>
    );
  }

  return (
    <div className="space-y-1.5 overflow-y-auto flex-1 pr-1">
      {hits.map((h) => {
        const isDiary = h.source_type === "diary";
        const canJump = isDiary
          ? Boolean(onJumpToDiary)
          : Boolean(onJumpToMessage && h.conversation_id > 0);
        const speakerTag = isDiary
          ? "日記"
          : h.persona_name
          ? `與 ${h.persona_name} 的對話`
          : "對話";
        const matchLabel =
          h.match_type === "hybrid"
            ? "雙重"
            : h.match_type === "semantic"
            ? "語意"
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
            <div className="flex items-center justify-between gap-1.5 mb-1">
              <span className="text-[10px] font-semibold text-[#B8593B] dark:text-[#F0AD93] truncate">
                {speakerTag}
              </span>
              <span className="text-[9px] text-[var(--wasat-text-muted)] shrink-0">
                {formatRelativeTime(h.created_at)}
              </span>
            </div>
            <div className="text-[var(--wasat-text)] line-clamp-3 leading-relaxed break-words [overflow-wrap:anywhere]">
              {cleanHitSnippet(h.content)}
            </div>
            <div className="mt-1.5 flex items-center justify-between gap-1">
              <span className={`text-[9px] px-1.5 py-0.5 rounded-full font-bold ${badgeClass}`}>
                {matchLabel}
              </span>
              {canJump && (
                <span className="flex items-center gap-0.5 text-[10px] font-semibold text-[#D97757] dark:text-[#E88D6D] opacity-0 group-hover:opacity-100 transition-opacity">
                  <span>查看</span>
                  <ArrowUpRight className="w-3 h-3" />
                </span>
              )}
            </div>
          </button>
        );
      })}
    </div>
  );
};
