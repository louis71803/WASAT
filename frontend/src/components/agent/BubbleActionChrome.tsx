import React, { useEffect, useRef, useState } from "react";
import { Check, Copy, CornerUpLeft } from "lucide-react";
import type { ParsedReplyQuote } from "@/components/agent/replyQuoteParser";

interface ReplyQuoteCardProps {
  quote: ParsedReplyQuote;
  variant: "user" | "assistant";
}

export const ReplyQuoteCard: React.FC<ReplyQuoteCardProps> = ({ quote, variant }) => {
  const isUser = variant === "user";
  return (
    <div
      className={`min-w-0 max-w-full overflow-hidden rounded-lg px-2.5 py-1.5 mb-1.5 border-l-2 text-[11px] leading-snug ${
        isUser
          ? "bg-black/15 border-white/80 text-white/95"
          : "bg-[#EFE7DB]/80 dark:bg-[#1E1B18]/80 border-[#D97757] dark:border-[#E88D6D] text-[var(--wasat-text)]"
      }`}
    >
      <div className="flex items-center flex-wrap gap-1.5 mb-0.5">
        <CornerUpLeft
          className={`w-3 h-3 shrink-0 ${
            isUser ? "text-white/85" : "text-[#D97757] dark:text-[#E88D6D]"
          }`}
        />
        <span className="font-semibold">
          {quote.speaker}
          {quote.timeStr ? ` ${quote.timeStr}` : ""}
        </span>
        {typeof quote.notificationId === "number" && (
          <span
            className={`px-1.5 py-0.5 rounded-full text-[10px] font-medium ${
              isUser
                ? "bg-white/20 text-white"
                : "bg-[#D97757]/15 text-[#B8593B] dark:bg-[#E88D6D]/20 dark:text-[#F0A88C]"
            }`}
          >
            通知 #{quote.notificationId}
          </span>
        )}
      </div>
      <div
        className={`min-w-0 break-all [overflow-wrap:anywhere] line-clamp-2 ${
          isUser ? "text-white/85" : "text-[var(--wasat-text-muted)]"
        }`}
      >
        {quote.snippet}
      </div>
    </div>
  );
};

interface BubbleHoverToolbarProps {
  canReply: boolean;
  canCopy: boolean;
  onReply: () => void;
  onCopy: () => void;
}

export const BubbleHoverToolbar: React.FC<BubbleHoverToolbarProps> = ({
  canReply,
  canCopy,
  onReply,
  onCopy,
}) => {
  const [copied, setCopied] = useState(false);
  const timerRef = useRef<number | null>(null);

  useEffect(
    () => () => {
      if (timerRef.current !== null) window.clearTimeout(timerRef.current);
    },
    []
  );

  if (!canReply && !canCopy) return null;

  const handleCopyClick = () => {
    onCopy();
    setCopied(true);
    if (timerRef.current !== null) window.clearTimeout(timerRef.current);
    timerRef.current = window.setTimeout(() => setCopied(false), 1200);
  };

  return (
    <div className="absolute -top-3 right-2 z-10 flex items-center gap-0.5 rounded-lg border border-[#E5DDD0] dark:border-[#3A342E] bg-[#FFFDF9]/95 dark:bg-[#26221F]/95 px-1 py-0.5 shadow-sm opacity-0 pointer-events-none group-hover/bubble:opacity-100 group-hover/bubble:pointer-events-auto focus-within:opacity-100 focus-within:pointer-events-auto transition-opacity">
      {canReply && (
        <button
          type="button"
          onClick={onReply}
          aria-label="回覆這一句"
          title="回覆這一句"
          className="p-1 rounded-md text-[var(--wasat-text-muted)] hover:text-[#D97757] dark:hover:text-[#E88D6D] hover:bg-[#F3ECE1] dark:hover:bg-[#332D28] transition-colors"
        >
          <CornerUpLeft className="w-3.5 h-3.5" />
        </button>
      )}
      {canCopy && (
        <button
          type="button"
          onClick={handleCopyClick}
          aria-label="複製文字"
          title={copied ? "已複製" : "複製文字"}
          className="p-1 rounded-md text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] hover:bg-[#F3ECE1] dark:hover:bg-[#332D28] transition-colors"
        >
          {copied ? (
            <Check className="w-3.5 h-3.5 text-emerald-500" />
          ) : (
            <Copy className="w-3.5 h-3.5" />
          )}
        </button>
      )}
    </div>
  );
};
