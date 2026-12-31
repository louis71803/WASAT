import React from "react";
import { MessageCircleHeart, Sparkles } from "lucide-react";
import type { DiaryEntryResponse } from "@/api/diary";

interface Props {
  entry: DiaryEntryResponse;
  showDesktopStage: boolean;
  requestingFeedback: boolean;
  onAskFeedback?: () => void;
}

export const DiaryMarginFeedbackCard: React.FC<Props> = ({
  entry,
  showDesktopStage,
  requestingFeedback,
  onAskFeedback,
}) => (
  <div className="relative mx-4 mb-4">
    {showDesktopStage && (
      <div
        data-avatar-anchor="diary-stage"
        aria-hidden="true"
        className="hidden md:block pointer-events-none absolute -left-[38px] top-1/2 -translate-y-1/2 w-[76px] h-[76px] rounded-full"
      />
    )}
    <div
      className={`p-3.5 rounded-xl bg-[#FAF3E8]/90 dark:bg-[#2A241E]/85 border border-[#E6D5BE] dark:border-[#42362B] space-y-2 ${
        showDesktopStage ? "md:pl-12" : ""
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 text-xs font-extrabold text-[#A85337] dark:text-[#F0A88C]">
          <MessageCircleHeart className="w-3.5 h-3.5" />
          <span>💬 夥伴頁邊批註</span>
          {entry.feedback_updated_at && (
            <span className="text-[10px] font-mono font-normal text-[var(--wasat-text-muted)]">
              ({entry.feedback_updated_at.slice(0, 16).replace("T", " ")})
            </span>
          )}
        </div>
        {onAskFeedback && (
          <button
            type="button"
            onClick={onAskFeedback}
            disabled={requestingFeedback}
            className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#D97757]/[0.12] hover:bg-[#D97757]/20 text-[#B8593B] dark:text-[#F0A88C] border border-[#D97757]/30 text-[11px] font-bold disabled:opacity-50 transition-colors"
          >
            <Sparkles className="w-3 h-3" />
            <span>{requestingFeedback ? "夥伴閱讀中..." : "✨ 請夥伴看看"}</span>
          </button>
        )}
      </div>
      {entry.agent_feedback ? (
        <p className="text-xs leading-relaxed whitespace-pre-wrap text-[var(--wasat-text)]">
          {entry.agent_feedback}
        </p>
      ) : (
        <p className="text-[11px] text-[var(--wasat-text-muted)]">
          尚無批註。點擊「✨ 請夥伴看看」，讓夥伴在頁邊留下溫暖回應（絕不更動你的日記原文）。
        </p>
      )}
    </div>
  </div>
);
