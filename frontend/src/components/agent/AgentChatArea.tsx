import React, { useCallback, useEffect } from "react";
import { Loader2, Sparkles } from "lucide-react";
import type { ConversationDetailResponse, PersonaResponse, ToolExecutionCard, ToolReceipt } from "@/api/agent";
import type { AttachmentSummary } from "@/api/attachments";
import type { MessageSticker } from "@/api/stickers";
import type {
  TransactionDraftResponse,
  FinanceOptionsResponse,
  TransactionDraftConfirmRequest,
} from "@/api/finance";
import { ChatMessageBubble, DevToolDebugCard } from "@/components/agent/ChatMessageBubble";
import { DraftConfirmCard } from "@/components/agent/DraftConfirmCard";
import { AgentChatHeader } from "@/components/agent/AgentChatHeader";
import { AgentChatInput } from "@/components/agent/AgentChatInput";
import type { ReplyTarget } from "@/components/agent/replyQuoteParser";
import { useAppStore } from "@/stores/useAppStore";
import { useAvatarStore } from "@/stores/useAvatarStore";

interface Props {
  activeConv: ConversationDetailResponse | null;
  optimisticUserMsg: string | null;
  streamingDelta: string;
  streamingAttachments: AttachmentSummary[];
  streamingReceipts?: ToolReceipt[];
  streamingSticker?: MessageSticker | null;
  revealingMessageId?: number | null;
  onClearRevealing?: () => void;
  isStreaming: boolean;
  demoLocked?: boolean;
  appEnv: string;
  liveTools: ToolExecutionCard[];
  pendingDrafts: TransactionDraftResponse[];
  financeOpts: FinanceOptionsResponse | null;
  inputMsg: string;
  textareaRef: React.RefObject<HTMLTextAreaElement | null>;
  messagesEndRef: React.RefObject<HTMLDivElement | null>;
  onChangeInput: (val: string) => void;
  onKeyDown: (e: React.KeyboardEvent<HTMLTextAreaElement>) => void;
  onSend: () => void;
  onConfirmDraft: (id: number, overrides?: TransactionDraftConfirmRequest) => Promise<void>;
  onCancelDraft: (id: number) => Promise<void>;
  pendingAttachments: AttachmentSummary[];
  uploadProgress: string | null;
  uploadError: string | null;
  isUploading: boolean;
  onSelectFiles: (files: File[]) => void;
  onRemovePending: (id: number) => void;
  onPaste: (e: React.ClipboardEvent<HTMLTextAreaElement>) => void;
  onDrop: (e: React.DragEvent<HTMLDivElement>) => void;
  onTogglePinAttachment: (att: AttachmentSummary) => void;
  leftSidebarOpen: boolean;
  rightSidebarOpen: boolean;
  onToggleLeftSidebar: () => void;
  onToggleRightSidebar: () => void;
  personas: PersonaResponse[];
  activePersona: PersonaResponse | null;
  switchingPersona: boolean;
  onSelectPersona: (persona: PersonaResponse) => Promise<void>;
  replyTarget: ReplyTarget | null;
  onReplyBubble: (target: ReplyTarget) => void;
  onCancelReply: () => void;
  highlightedMessageId?: number | null;
  onClearHighlight?: () => void;
}

export const AgentChatArea: React.FC<Props> = ({
  activeConv,
  optimisticUserMsg,
  streamingDelta,
  streamingAttachments,
  streamingReceipts,
  streamingSticker = null,
  revealingMessageId = null,
  onClearRevealing,
  isStreaming,
  demoLocked = false,
  appEnv,
  liveTools,
  pendingDrafts,
  financeOpts,
  inputMsg,
  textareaRef,
  messagesEndRef,
  onChangeInput,
  onKeyDown,
  onSend,
  onConfirmDraft,
  onCancelDraft,
  pendingAttachments,
  uploadProgress,
  uploadError,
  isUploading,
  onSelectFiles,
  onRemovePending,
  onPaste,
  onDrop,
  onTogglePinAttachment,
  leftSidebarOpen,
  rightSidebarOpen,
  onToggleLeftSidebar,
  onToggleRightSidebar,
  personas,
  activePersona,
  switchingPersona,
  onSelectPersona,
  replyTarget,
  onReplyBubble,
  onCancelReply,
  highlightedMessageId = null,
  onClearHighlight,
}) => {
  const botName = useAppStore((s) => s.botName);
  const activePack = useAvatarStore((s) => s.activePack);
  const chatStageExpanded = useAvatarStore((s) => s.chatStageExpanded);
  const setChatStageExpanded = useAvatarStore((s) => s.setChatStageExpanded);

  const handleRevealProgress = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messagesEndRef]);

  useEffect(() => {
    if (!highlightedMessageId || !activeConv) return;
    const raf = window.requestAnimationFrame(() => {
      const target = document.querySelector<HTMLElement>(`[data-message-id="${highlightedMessageId}"]`);
      target?.scrollIntoView({ behavior: "smooth", block: "center" });
    });
    const timer = window.setTimeout(() => {
      onClearHighlight?.();
    }, 2400);
    return () => {
      window.cancelAnimationFrame(raf);
      window.clearTimeout(timer);
    };
  }, [highlightedMessageId, activeConv, onClearHighlight]);

  const displayName = activePersona?.name.trim() || botName.trim() || "W.A.S.A.T.";
  const showDesktopStage = Boolean(activePack && chatStageExpanded);
  const isPureChatMode = !leftSidebarOpen && !rightSidebarOpen;
  const hasStreamingContent = Boolean(streamingDelta || streamingAttachments.length > 0 || streamingSticker);
  const lastSavedMsg = activeConv?.messages[activeConv.messages.length - 1];
  const effectiveOptimisticMsg =
    optimisticUserMsg &&
    !(lastSavedMsg?.role === "user" && lastSavedMsg.content.trim() === optimisticUserMsg.trim())
      ? optimisticUserMsg
      : null;

  return (
    <div
      data-chat-card="true"
      data-mascot-rail="chat-top"
      data-tour-id="agent-main-stage"
      className={`relative wasat-pane rounded-2xl flex flex-col min-w-0 ${
        isPureChatMode ? "w-full max-w-3xl mx-auto" : "flex-1"
      }`}
    >
      <AgentChatHeader
        displayName={displayName}
        activeConv={activeConv}
        isStreaming={isStreaming}
        hasActivePack={Boolean(activePack)}
        chatStageExpanded={chatStageExpanded}
        onToggleChatStage={() => setChatStageExpanded(!chatStageExpanded)}
        leftSidebarOpen={leftSidebarOpen}
        rightSidebarOpen={rightSidebarOpen}
        onToggleLeftSidebar={onToggleLeftSidebar}
        onToggleRightSidebar={onToggleRightSidebar}
        personas={personas}
        activePersona={activePersona}
        switchingPersona={switchingPersona}
        onSelectPersona={onSelectPersona}
      />

      <div
        className={`flex-1 min-h-0 overflow-y-auto overflow-x-hidden p-4 pb-7 ${
          showDesktopStage ? "md:pl-14" : ""
        }`}
      >
        <div className="min-h-full min-w-0 flex flex-col">
          {(!activeConv?.messages || activeConv.messages.length === 0) &&
          !effectiveOptimisticMsg &&
          !hasStreamingContent ? (
            <div className="my-auto flex flex-col items-center justify-center text-center text-[var(--wasat-text-muted)] p-8 space-y-2.5">
              <div className="w-10 h-10 rounded-2xl bg-[var(--wasat-accent-soft)] border border-[#D97757]/25 flex items-center justify-center">
                <Sparkles className="w-5 h-5 text-[#D97757] dark:text-[#E88D6D]" />
              </div>
              <p className="text-sm font-semibold text-[var(--wasat-text)]">
                我是您的個人夥伴 {displayName}
              </p>
              <p className="text-xs text-[var(--wasat-text-muted)] max-w-sm">
                支援跨時區排程、習慣打卡與多幣別記帳。記帳前會先產生待確認草稿卡片供您修改後入帳！
              </p>
            </div>
          ) : (
            <div className="mt-auto min-w-0 space-y-4">
              {activeConv?.messages.map((m) => (
                <ChatMessageBubble
                  key={m.id}
                  messageId={m.id}
                  role={m.role}
                  content={m.content}
                  bubbles={m.bubbles}
                  toolReceipts={m.tool_receipts}
                  speakerName={displayName}
                  createdAt={m.created_at}
                  isRevealing={revealingMessageId === m.id}
                  isHighlighted={highlightedMessageId === m.id}
                  attachments={m.attachments}
                  sticker={m.sticker}
                  onTogglePinAttachment={onTogglePinAttachment}
                  onReplyBubble={onReplyBubble}
                  onRevealProgress={handleRevealProgress}
                  onRevealComplete={onClearRevealing}
                />
              ))}

              {effectiveOptimisticMsg && (
                <ChatMessageBubble role="user" content={effectiveOptimisticMsg} />
              )}

              {appEnv === "development" &&
                liveTools.map((tc, idx) => <DevToolDebugCard key={idx} tool={tc} />)}

              {isStreaming && !hasStreamingContent && (
                <div className="flex items-center gap-2 text-xs text-[var(--wasat-text-muted)] pl-1">
                  <Loader2 className="w-3.5 h-3.5 animate-spin text-[#D97757] dark:text-[#E88D6D]" />
                  <span>思考與處理中…</span>
                </div>
              )}

              {hasStreamingContent && (
                <ChatMessageBubble
                  role="assistant"
                  content={streamingDelta}
                  attachments={streamingAttachments}
                  toolReceipts={streamingReceipts}
                  sticker={streamingSticker}
                  onTogglePinAttachment={onTogglePinAttachment}
                  isStreaming
                />
              )}

              {pendingDrafts.map((draft) => (
                <DraftConfirmCard
                  key={draft.id}
                  draft={draft}
                  options={financeOpts}
                  onConfirm={onConfirmDraft}
                  onCancel={onCancelDraft}
                />
              ))}
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>
      </div>

      {showDesktopStage && (
        <div className="hidden md:block relative h-0 overflow-visible pointer-events-none">
          <div
            data-avatar-anchor="chat-stage"
            aria-hidden="true"
            className="absolute -left-[44px] bottom-2 w-[88px] h-[88px] rounded-full"
          />
        </div>
      )}

      <AgentChatInput
        inputMsg={inputMsg}
        isStreaming={isStreaming}
        demoLocked={demoLocked}
        textareaRef={textareaRef}
        onChange={onChangeInput}
        onKeyDown={onKeyDown}
        onSend={onSend}
        pendingAttachments={pendingAttachments}
        uploadProgress={uploadProgress}
        uploadError={uploadError}
        isUploading={isUploading}
        onSelectFiles={onSelectFiles}
        onRemovePending={onRemovePending}
        onPaste={onPaste}
        onDrop={onDrop}
        replyTarget={replyTarget}
        onCancelReply={onCancelReply}
      />
    </div>
  );
};
