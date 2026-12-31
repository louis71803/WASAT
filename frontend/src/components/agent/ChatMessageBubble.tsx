import React, { useCallback, useMemo, useState } from "react";
import { User, Wrench } from "lucide-react";
import type { ToolExecutionCard, ToolReceipt } from "@/api/agent";
import type { AttachmentSummary } from "@/api/attachments";
import type { MessageSticker } from "@/api/stickers";
import { BubbleHoverToolbar, ReplyQuoteCard } from "@/components/agent/BubbleActionChrome";
import { BubbleAttachmentList } from "@/components/agent/BubbleAttachmentList";
import { BubbleContextMenu } from "@/components/agent/BubbleContextMenu";
import { splitAssistantBubbles } from "@/components/agent/bubbleSplitter";
import {
  formatLocalTimeHHMM,
  parseMessageWithReplyQuote,
  sanitizeReplySnippet,
  type ReplyTarget,
} from "@/components/agent/replyQuoteParser";
import { StickerBubble } from "@/components/agent/StickerBubble";
import { ToolReceiptPills } from "@/components/agent/ToolReceiptPills";
import { useStaggeredBubbleReveal } from "@/components/agent/useStaggeredBubbleReveal";
import { SimpleMarkdown } from "@/components/common/SimpleMarkdown";
import { useAppStore } from "@/stores/useAppStore";

interface BubbleProps {
  messageId?: number;
  role: string;
  content: string;
  bubbles?: string[];
  toolReceipts?: ToolReceipt[];
  speakerName?: string;
  createdAt?: string;
  isStreaming?: boolean;
  isRevealing?: boolean;
  isHighlighted?: boolean;
  attachments?: AttachmentSummary[];
  sticker?: MessageSticker | null;
  onTogglePinAttachment?: (att: AttachmentSummary) => void;
  onReplyBubble?: (target: ReplyTarget) => void;
  onRevealProgress?: () => void;
  onRevealComplete?: () => void;
}

interface MenuState {
  x: number;
  y: number;
  snippet: string;
  copyText: string;
}

function copyToClipboard(text: string): void {
  if (!text) return;
  if (navigator.clipboard?.writeText) {
    void navigator.clipboard.writeText(text).catch(() => undefined);
  }
}

export const ChatMessageBubble: React.FC<BubbleProps> = ({
  messageId,
  role,
  content,
  bubbles: explicitBubbles,
  toolReceipts,
  speakerName,
  createdAt,
  isStreaming = false,
  isRevealing = false,
  isHighlighted = false,
  attachments,
  sticker = null,
  onTogglePinAttachment,
  onReplyBubble,
  onRevealProgress,
  onRevealComplete,
}) => {
  const [menu, setMenu] = useState<MenuState | null>(null);
  const bubbleSplitEnabled = useAppStore((s) => s.chatBubbleSplitEnabled);
  const isUser = role === "user";
  const canReply = typeof messageId === "number" && Boolean(onReplyBubble) && !isStreaming;
  const resolvedSpeaker = isUser ? "你的先前訊息" : (speakerName?.trim() || "夥伴");
  const timeStr = formatLocalTimeHHMM(createdAt);

  const parsed = useMemo(() => parseMessageWithReplyQuote(content), [content]);
  const assistantBubbles = useMemo(() => {
    if (isUser) return [];
    if (explicitBubbles && explicitBubbles.length > 0) return explicitBubbles;
    return parsed.body.trim() ? splitAssistantBubbles(parsed.body, bubbleSplitEnabled) : [];
  }, [isUser, explicitBubbles, parsed.body, bubbleSplitEnabled]);

  const { visibleCount, isComplete } = useStaggeredBubbleReveal(
    assistantBubbles,
    !isUser && isRevealing,
    onRevealProgress,
    onRevealComplete
  );

  const handleReplySnippet = useCallback(
    (rawSnippet: string) => {
      if (typeof messageId !== "number" || !onReplyBubble) return;
      const clean = sanitizeReplySnippet(rawSnippet);
      if (!clean) return;
      onReplyBubble({ messageId, speaker: resolvedSpeaker, snippet: clean, timeStr: timeStr || undefined });
    },
    [messageId, onReplyBubble, resolvedSpeaker, timeStr]
  );

  const openSmartContextMenu = useCallback(
    (e: React.MouseEvent, snippet: string, copyText?: string) => {
      const selected = window.getSelection()?.toString().trim();
      if (selected) return;
      const targetText = copyText ?? snippet;
      if (!canReply && !targetText.trim()) return;
      e.preventDefault();
      setMenu({ x: e.clientX, y: e.clientY, snippet, copyText: targetText });
    },
    [canReply]
  );

  const hasAttachments = Boolean(attachments && attachments.length > 0);
  const attFallbackSnippet = hasAttachments && attachments ? `[附件：${attachments[0].filename}]` : "";

  if (isUser) {
    const cleanBody = parsed.body.trim();
    const showTextCard = Boolean(parsed.quote || cleanBody);
    const replyText = cleanBody || attFallbackSnippet || parsed.quote?.snippet || "";
    return (
      <div
        data-message-id={messageId}
        className={`flex gap-3 justify-end min-w-0 max-w-full transition-all duration-500 ${
          isHighlighted
            ? "rounded-2xl ring-2 ring-[#D97757]/75 dark:ring-[#E88D6D]/80 bg-[#D97757]/10 dark:bg-[#E88D6D]/[0.12] p-1.5 -m-1.5"
            : ""
        }`}
      >
        <div className="min-w-0 max-w-[82%] sm:max-w-[78%] space-y-1.5 flex flex-col items-end">
          {hasAttachments && attachments && (
            <BubbleAttachmentList
              variant="user"
              attachments={attachments}
              canReply={canReply}
              onReplySnippet={handleReplySnippet}
              onCopySnippet={copyToClipboard}
              onContextMenuSnippet={(e, snip) => openSmartContextMenu(e, snip)}
              onTogglePinAttachment={onTogglePinAttachment}
            />
          )}
          {showTextCard && (
            <div className="group/bubble relative min-w-0 max-w-full">
              <BubbleHoverToolbar
                canReply={canReply && Boolean(replyText)}
                canCopy={Boolean(cleanBody || replyText)}
                onReply={() => handleReplySnippet(replyText)}
                onCopy={() => copyToClipboard(cleanBody || replyText)}
              />
              <div
                onContextMenu={(e) => openSmartContextMenu(e, replyText, cleanBody || replyText)}
                className="min-w-0 max-w-full overflow-hidden rounded-2xl p-3.5 text-xs space-y-1 bg-[#D97757] dark:bg-[#C86B4C] text-white rounded-br-none shadow-sm"
              >
                {parsed.quote && <ReplyQuoteCard quote={parsed.quote} variant="user" />}
                {cleanBody && (
                  <p className="min-w-0 whitespace-pre-wrap leading-relaxed break-words [overflow-wrap:anywhere]">
                    {parsed.body}
                  </p>
                )}
              </div>
            </div>
          )}
        </div>
        <div className="w-7 h-7 rounded-xl bg-[#EDE5D9] dark:bg-[#332D28] text-[var(--wasat-text)] flex items-center justify-center shrink-0">
          <User className="w-4 h-4" />
        </div>
        {menu && (
          <BubbleContextMenu
            x={menu.x}
            y={menu.y}
            canReply={canReply && Boolean(menu.snippet.trim())}
            canCopy={Boolean(menu.copyText.trim())}
            onReply={() => handleReplySnippet(menu.snippet)}
            onCopy={() => copyToClipboard(menu.copyText)}
            onClose={() => setMenu(null)}
          />
        )}
      </div>
    );
  }

  const visibleBubbles = assistantBubbles.slice(0, visibleCount);
  const showQuoteOnlyCard = Boolean(parsed.quote && assistantBubbles.length === 0);
  const showRevealDots = isRevealing && !isComplete;
  const showReceipts = (!isRevealing || isComplete) && Boolean(toolReceipts && toolReceipts.length > 0);
  const showSticker = (!isRevealing || isComplete) && Boolean(sticker && sticker.url);

  return (
    <div
      data-message-id={messageId}
      className={`min-w-0 max-w-full space-y-1.5 transition-all duration-500 ${
        isHighlighted
          ? "rounded-2xl ring-2 ring-[#D97757]/75 dark:ring-[#E88D6D]/80 bg-[#D97757]/10 dark:bg-[#E88D6D]/[0.12] p-1.5 -m-1.5"
          : ""
      }`}
    >
      {showQuoteOnlyCard && parsed.quote && (
        <div className="flex justify-start min-w-0 max-w-full">
          <div className="min-w-0 max-w-[82%] sm:max-w-[78%] overflow-hidden rounded-2xl p-3 text-xs bg-[#F5EFE6] dark:bg-[#26221F] text-[var(--wasat-text)] rounded-bl-none border border-[#E5DDD0] dark:border-[#342F2A]">
            <ReplyQuoteCard quote={parsed.quote} variant="assistant" />
          </div>
        </div>
      )}
      {visibleBubbles.map((bubbleText, idx) => (
        <div key={idx} className={`flex justify-start min-w-0 max-w-full ${isRevealing ? "wasat-bubble-in" : ""}`}>
          <div className="group/bubble relative min-w-0 max-w-[82%] sm:max-w-[78%]">
            <BubbleHoverToolbar
              canReply={canReply}
              canCopy={Boolean(bubbleText.trim())}
              onReply={() => handleReplySnippet(bubbleText)}
              onCopy={() => copyToClipboard(bubbleText)}
            />
            <div
              onContextMenu={(e) => openSmartContextMenu(e, bubbleText)}
              className={`min-w-0 max-w-full overflow-hidden rounded-2xl p-3.5 text-xs space-y-1 bg-[#F5EFE6] dark:bg-[#26221F] text-[var(--wasat-text)] rounded-bl-none border border-[#E5DDD0] dark:border-[#342F2A] ${
                isStreaming && idx === visibleBubbles.length - 1 ? "ring-1 ring-[#D97757]/25" : ""
              }`}
            >
              {idx === 0 && parsed.quote && <ReplyQuoteCard quote={parsed.quote} variant="assistant" />}
              <SimpleMarkdown content={bubbleText} />
            </div>
          </div>
        </div>
      ))}
      {showRevealDots && (
        <div className="flex items-center gap-1 pl-2 pt-0.5" aria-hidden="true">
          <span className="w-1.5 h-1.5 rounded-full bg-[#D97757]/55 animate-pulse" />
          <span className="w-1.5 h-1.5 rounded-full bg-[#D97757]/40 animate-pulse [animation-delay:150ms]" />
          <span className="w-1.5 h-1.5 rounded-full bg-[#D97757]/25 animate-pulse [animation-delay:300ms]" />
        </div>
      )}
      {showReceipts && <ToolReceiptPills receipts={toolReceipts} />}
      {showSticker && sticker && <StickerBubble sticker={sticker} animateIn={isRevealing} />}
      {hasAttachments && attachments && (
        <BubbleAttachmentList
          variant="assistant"
          attachments={attachments}
          canReply={canReply}
          onReplySnippet={handleReplySnippet}
          onCopySnippet={copyToClipboard}
          onContextMenuSnippet={(e, snip) => openSmartContextMenu(e, snip)}
          onTogglePinAttachment={onTogglePinAttachment}
        />
      )}
      {menu && (
        <BubbleContextMenu
          x={menu.x}
          y={menu.y}
          canReply={canReply && Boolean(menu.snippet.trim())}
          canCopy={Boolean(menu.copyText.trim())}
          onReply={() => handleReplySnippet(menu.snippet)}
          onCopy={() => copyToClipboard(menu.copyText)}
          onClose={() => setMenu(null)}
        />
      )}
    </div>
  );
};

interface ToolCardProps {
  tool: ToolExecutionCard;
}

export const DevToolDebugCard: React.FC<ToolCardProps> = ({ tool }) => (
  <div className="bg-[#FAF6F0] dark:bg-[#26221F]/70 border border-[#E5DDD0] dark:border-[#342F2A] rounded-xl p-2.5 text-[11px] font-mono space-y-1">
    <div className="flex items-center gap-1.5 text-[#D97757] dark:text-[#E88D6D] font-bold">
      <Wrench className="w-3.5 h-3.5" />
      <span>Tool: {tool.tool_name}</span>
    </div>
    <div className="text-[var(--wasat-text-muted)] truncate">Args: {JSON.stringify(tool.arguments)}</div>
  </div>
);
