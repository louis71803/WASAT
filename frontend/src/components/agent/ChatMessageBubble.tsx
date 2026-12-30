import React, { useCallback, useState } from "react";
import { User, Wrench } from "lucide-react";
import type { ToolExecutionCard } from "@/api/agent";
import type { AttachmentSummary } from "@/api/attachments";
import { BubbleHoverToolbar, ReplyQuoteCard } from "@/components/agent/BubbleActionChrome";
import { BubbleAttachmentList } from "@/components/agent/BubbleAttachmentList";
import { BubbleContextMenu } from "@/components/agent/BubbleContextMenu";
import {
  formatLocalTimeHHMM,
  parseMessageWithReplyQuote,
  sanitizeReplySnippet,
  type ReplyTarget,
} from "@/components/agent/replyQuoteParser";
import { SimpleMarkdown } from "@/components/common/SimpleMarkdown";

interface BubbleProps {
  messageId?: number;
  role: string;
  content: string;
  speakerName?: string;
  createdAt?: string;
  isStreaming?: boolean;
  isHighlighted?: boolean;
  attachments?: AttachmentSummary[];
  onTogglePinAttachment?: (att: AttachmentSummary) => void;
  onReplyBubble?: (target: ReplyTarget) => void;
}

interface MenuState {
  x: number;
  y: number;
  snippet: string;
  copyText: string;
}

function splitAssistantBubbles(content: string): string[] {
  if (!content.includes("|||")) return [content];
  const parts: string[] = [];
  let buf = "";
  let inFence = false;
  let i = 0;

  while (i < content.length) {
    if (content.startsWith("```", i)) {
      inFence = !inFence;
      buf += "```";
      i += 3;
      continue;
    }
    if (!inFence && content.startsWith("|||", i)) {
      const trimmed = buf.trim();
      if (trimmed) parts.push(trimmed);
      buf = "";
      i += 3;
      continue;
    }
    buf += content[i];
    i += 1;
  }
  const tail = buf.trim();
  if (tail) parts.push(tail);
  return parts.length > 0 ? parts : [content];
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
  speakerName,
  createdAt,
  isStreaming = false,
  isHighlighted = false,
  attachments,
  onTogglePinAttachment,
  onReplyBubble,
}) => {
  const [menu, setMenu] = useState<MenuState | null>(null);
  const isUser = role === "user";
  const canReply = typeof messageId === "number" && Boolean(onReplyBubble) && !isStreaming;
  const resolvedSpeaker = isUser ? "你的先前訊息" : (speakerName?.trim() || "夥伴");
  const timeStr = formatLocalTimeHHMM(createdAt);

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

  const parsed = parseMessageWithReplyQuote(content);
  const hasAttachments = Boolean(attachments && attachments.length > 0);
  const attFallbackSnippet = hasAttachments && attachments ? `[附件：${attachments[0].filename}]` : "";

  if (isUser) {
    const cleanBody = parsed.body.trim();
    const showTextCard = Boolean(parsed.quote || cleanBody);
    const replyText = cleanBody || attFallbackSnippet || parsed.quote?.snippet || "";
    return (
      <div
        data-message-id={messageId}
        className={`flex gap-3 justify-end transition-all duration-500 ${
          isHighlighted
            ? "rounded-2xl ring-2 ring-[#D97757]/75 dark:ring-[#E88D6D]/80 bg-[#D97757]/10 dark:bg-[#E88D6D]/12 p-1.5 -m-1.5"
            : ""
        }`}
      >
        <div className="max-w-[80%] space-y-1.5 flex flex-col items-end">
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
            <div
              onContextMenu={(e) => openSmartContextMenu(e, replyText, cleanBody || replyText)}
              className="group/bubble relative rounded-2xl p-3.5 text-xs space-y-1 bg-[#D97757] dark:bg-[#C86B4C] text-white rounded-br-none shadow-sm"
            >
              <BubbleHoverToolbar
                canReply={canReply && Boolean(replyText)}
                canCopy={Boolean(cleanBody || replyText)}
                onReply={() => handleReplySnippet(replyText)}
                onCopy={() => copyToClipboard(cleanBody || replyText)}
              />
              {parsed.quote && <ReplyQuoteCard quote={parsed.quote} variant="user" />}
              {cleanBody && <p className="whitespace-pre-wrap leading-relaxed">{parsed.body}</p>}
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

  const bubbles = parsed.body.trim() ? splitAssistantBubbles(parsed.body) : [];
  const showQuoteOnlyCard = Boolean(parsed.quote && bubbles.length === 0);

  return (
    <div
      data-message-id={messageId}
      className={`space-y-1.5 transition-all duration-500 ${
        isHighlighted
          ? "rounded-2xl ring-2 ring-[#D97757]/75 dark:ring-[#E88D6D]/80 bg-[#D97757]/10 dark:bg-[#E88D6D]/12 p-1.5 -m-1.5"
          : ""
      }`}
    >
      {showQuoteOnlyCard && parsed.quote && (
        <div className="flex justify-start">
          <div className="max-w-[85%] rounded-2xl p-3 text-xs bg-[#F5EFE6] dark:bg-[#26221F] text-[var(--wasat-text)] rounded-bl-none border border-[#E5DDD0] dark:border-[#342F2A]">
            <ReplyQuoteCard quote={parsed.quote} variant="assistant" />
          </div>
        </div>
      )}
      {bubbles.map((bubbleText, idx) => (
        <div key={idx} className="flex justify-start">
          <div
            onContextMenu={(e) => openSmartContextMenu(e, bubbleText)}
            className={`group/bubble relative max-w-[85%] rounded-2xl p-3.5 text-xs space-y-1 bg-[#F5EFE6] dark:bg-[#26221F] text-[var(--wasat-text)] rounded-bl-none border border-[#E5DDD0] dark:border-[#342F2A] ${
              isStreaming && idx === bubbles.length - 1 ? "ring-1 ring-[#D97757]/25" : ""
            }`}
          >
            <BubbleHoverToolbar
              canReply={canReply}
              canCopy={Boolean(bubbleText.trim())}
              onReply={() => handleReplySnippet(bubbleText)}
              onCopy={() => copyToClipboard(bubbleText)}
            />
            {idx === 0 && parsed.quote && <ReplyQuoteCard quote={parsed.quote} variant="assistant" />}
            <SimpleMarkdown content={bubbleText} />
          </div>
        </div>
      ))}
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
