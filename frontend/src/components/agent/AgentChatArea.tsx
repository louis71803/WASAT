import React from "react";
import {
  Loader2,
  PanelLeftClose,
  PanelLeftOpen,
  PanelRightClose,
  PanelRightOpen,
  Sparkles,
} from "lucide-react";
import type { ConversationDetailResponse, ToolExecutionCard } from "@/api/agent";
import type { AttachmentSummary } from "@/api/attachments";
import type {
  TransactionDraftResponse,
  FinanceOptionsResponse,
  TransactionDraftConfirmRequest,
} from "@/api/finance";
import { ChatMessageBubble, DevToolDebugCard } from "@/components/agent/ChatMessageBubble";
import { DraftConfirmCard } from "@/components/agent/DraftConfirmCard";
import { AgentChatInput } from "@/components/agent/AgentChatInput";
import { useAppStore } from "@/stores/useAppStore";
import { useAvatarStore } from "@/stores/useAvatarStore";

interface Props {
  activeConv: ConversationDetailResponse | null;
  optimisticUserMsg: string | null;
  streamingDelta: string;
  streamingAttachments: AttachmentSummary[];
  isStreaming: boolean;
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
}

export const AgentChatArea: React.FC<Props> = ({
  activeConv,
  optimisticUserMsg,
  streamingDelta,
  streamingAttachments,
  isStreaming,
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
}) => {
  const botName = useAppStore((s) => s.botName);
  const activePack = useAvatarStore((s) => s.activePack);
  const chatStageExpanded = useAvatarStore((s) => s.chatStageExpanded);
  const setChatStageExpanded = useAvatarStore((s) => s.setChatStageExpanded);

  const displayName = botName.trim() || "W.A.S.A.T.";
  const showDesktopStage = Boolean(activePack && chatStageExpanded);
  const isPureChatMode = !leftSidebarOpen && !rightSidebarOpen;
  const hasStreamingContent = Boolean(streamingDelta || streamingAttachments.length > 0);

  return (
    <div
      data-chat-card="true"
      className={`relative wasat-pane rounded-2xl flex flex-col min-w-0 ${
        isPureChatMode ? "w-full max-w-3xl mx-auto" : "flex-1"
      }`}
    >
      <div className="flex items-center justify-between gap-3 px-4 py-2.5 border-b border-dashed border-[var(--wasat-border)] rounded-t-2xl">
        <div className="flex items-center gap-2.5 min-w-0">
          <button
            type="button"
            onClick={onToggleLeftSidebar}
            title={leftSidebarOpen ? "收合左側對話欄" : "展開左側對話欄"}
            aria-label="收合或展開左側對話欄"
            className="hidden md:inline-flex items-center justify-center w-7 h-7 rounded-lg border border-[var(--wasat-border)] bg-[var(--wasat-surface)]/80 text-[var(--wasat-text-muted)] hover:text-[#D97757] dark:hover:text-[#E88D6D] hover:border-[#D97757]/45 transition-colors shrink-0"
          >
            {leftSidebarOpen ? (
              <PanelLeftClose className="w-3.5 h-3.5" />
            ) : (
              <PanelLeftOpen className="w-3.5 h-3.5" />
            )}
          </button>
          <div className="min-w-0">
            <div className="text-xs font-extrabold text-[var(--wasat-text)] truncate">
              {displayName}
            </div>
            <div className="text-[11px] text-[var(--wasat-text-muted)] truncate">
              {isStreaming
                ? "思考與回覆中…"
                : activeConv?.title || "隨時陪伴對話、記帳與排程"}
            </div>
          </div>
        </div>

        <div className="flex items-center gap-1.5 shrink-0">
          {activePack && (
            <button
              type="button"
              onClick={() => setChatStageExpanded(!chatStageExpanded)}
              title={chatStageExpanded ? "收合夥伴舞台回側欄" : "展開夥伴對話舞台"}
              aria-label={chatStageExpanded ? "收合夥伴舞台回側欄" : "展開夥伴對話舞台"}
              className={`hidden md:inline-flex items-center justify-center w-7 h-7 rounded-lg border transition-colors ${
                chatStageExpanded
                  ? "border-[#D97757]/35 bg-[#D97757]/10 text-[#D97757] dark:text-[#E88D6D]"
                  : "border-[var(--wasat-border)] bg-[var(--wasat-surface)]/80 text-[var(--wasat-text-muted)] hover:text-[#D97757] dark:hover:text-[#E88D6D]"
              }`}
            >
              <Sparkles className="w-3.5 h-3.5" />
            </button>
          )}
          <span
            className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${
              isStreaming
                ? "bg-[#D97757]/12 text-[#D97757] dark:text-[#E88D6D] border-[#D97757]/25"
                : "bg-[#4F8A6E]/10 text-[#4F8A6E] dark:text-[#6EB08F] border-[#4F8A6E]/25"
            }`}
          >
            {isStreaming ? "思考中" : "陪伴中"}
          </span>
          <button
            type="button"
            onClick={onToggleRightSidebar}
            title={rightSidebarOpen ? "收合右側記憶欄" : "展開右側記憶欄"}
            aria-label="收合或展開右側記憶欄"
            className="hidden lg:inline-flex items-center justify-center w-7 h-7 rounded-lg border border-[var(--wasat-border)] bg-[var(--wasat-surface)]/80 text-[var(--wasat-text-muted)] hover:text-[#D97757] dark:hover:text-[#E88D6D] hover:border-[#D97757]/45 transition-colors shrink-0"
          >
            {rightSidebarOpen ? (
              <PanelRightClose className="w-3.5 h-3.5" />
            ) : (
              <PanelRightOpen className="w-3.5 h-3.5" />
            )}
          </button>
        </div>
      </div>

      <div
        className={`flex-1 min-h-0 overflow-y-auto p-4 pb-7 ${
          showDesktopStage ? "md:pl-14" : ""
        }`}
      >
        <div className="min-h-full flex flex-col">
          {(!activeConv?.messages || activeConv.messages.length === 0) &&
          !optimisticUserMsg &&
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
            <div className="mt-auto space-y-4">
              {activeConv?.messages.map((m) => (
                <ChatMessageBubble
                  key={m.id}
                  role={m.role}
                  content={m.content}
                  attachments={m.attachments}
                  onTogglePinAttachment={onTogglePinAttachment}
                />
              ))}

              {optimisticUserMsg && (
                <ChatMessageBubble role="user" content={optimisticUserMsg} />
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
      />
    </div>
  );
};
