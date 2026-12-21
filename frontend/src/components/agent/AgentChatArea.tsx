import React from "react";
import { Bot, Loader2 } from "lucide-react";
import type { ConversationDetailResponse, ToolExecutionCard } from "@/api/agent";
import type { AttachmentSummary } from "@/api/attachments";
import type { TransactionDraftResponse, FinanceOptionsResponse, TransactionDraftConfirmRequest } from "@/api/finance";
import { ChatMessageBubble, DevToolDebugCard } from "@/components/agent/ChatMessageBubble";
import { DraftConfirmCard } from "@/components/agent/DraftConfirmCard";
import { AgentChatInput } from "@/components/agent/AgentChatInput";

interface Props {
  activeConv: ConversationDetailResponse | null;
  optimisticUserMsg: string | null;
  streamingDelta: string;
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
}

export const AgentChatArea: React.FC<Props> = ({
  activeConv,
  optimisticUserMsg,
  streamingDelta,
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
}) => {
  return (
    <div className="flex-1 bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 flex flex-col overflow-hidden shadow-sm">
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {(!activeConv?.messages || activeConv.messages.length === 0) &&
          !optimisticUserMsg &&
          !streamingDelta && (
            <div className="h-full flex flex-col items-center justify-center text-center text-slate-400 p-8 space-y-2">
              <Bot className="w-10 h-10 text-indigo-400 opacity-60" />
              <p className="text-sm font-semibold text-slate-600 dark:text-slate-300">
                我是您的個人助理 W.A.S.A.T.
              </p>
              <p className="text-xs text-slate-400 max-w-sm">
                支援跨時區排程、習慣打卡與多幣別記帳。記帳前會先產生待確認草稿卡片供您修改後入帳！
              </p>
            </div>
          )}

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

        {isStreaming && !streamingDelta && (
          <div className="flex items-center gap-2 text-xs text-slate-400 pl-1">
            <Loader2 className="w-3.5 h-3.5 animate-spin text-indigo-500" />
            <span>思考與處理中…</span>
          </div>
        )}

        {streamingDelta && (
          <ChatMessageBubble role="assistant" content={streamingDelta} isStreaming />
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

        <div ref={messagesEndRef} />
      </div>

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
