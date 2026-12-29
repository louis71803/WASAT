import React from "react";
import { CornerUpLeft, X } from "lucide-react";
import type { ReplyTarget } from "@/components/agent/replyQuoteParser";

interface ReplyContextBarProps {
  replyTarget: ReplyTarget;
  onCancel: () => void;
}

export const ReplyContextBar: React.FC<ReplyContextBarProps> = ({
  replyTarget,
  onCancel,
}) => (
  <div
    data-reply-context-bar="true"
    className="flex items-center justify-between gap-2 px-3 py-2 rounded-xl bg-[#F7F3EB] dark:bg-[#2A2622] border border-[#E5DDD0] dark:border-[#3A342E] border-l-[3px] border-l-[#D97757] dark:border-l-[#E88D6D] text-xs"
  >
    <div className="min-w-0 flex-1 flex items-center gap-2">
      <CornerUpLeft className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D] shrink-0" />
      <div className="min-w-0 flex-1">
        <div className="text-[11px] font-semibold text-[#A85337] dark:text-[#F0A88C] leading-tight">
          正在回覆 {replyTarget.speaker}
        </div>
        <div className="text-[11px] text-[var(--wasat-text-muted)] truncate leading-snug">
          {replyTarget.snippet}
        </div>
      </div>
    </div>
    <button
      type="button"
      onClick={onCancel}
      aria-label="取消回覆"
      title="取消回覆（Esc）"
      className="p-1 rounded-lg text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] hover:bg-[#EAE1D3] dark:hover:bg-[#3A342E] transition-colors shrink-0"
    >
      <X className="w-3.5 h-3.5" />
    </button>
  </div>
);
