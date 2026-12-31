import React, { useEffect } from "react";
import { Send } from "lucide-react";
import type { AttachmentSummary } from "@/api/attachments";
import { AttachmentTray } from "@/components/agent/AttachmentTray";
import { ReplyContextBar } from "@/components/agent/ReplyContextBar";
import type { ReplyTarget } from "@/components/agent/replyQuoteParser";
import { useAvatarStore } from "@/stores/useAvatarStore";

interface Props {
  inputMsg: string;
  isStreaming: boolean;
  demoLocked?: boolean;
  textareaRef: React.RefObject<HTMLTextAreaElement | null>;
  onChange: (val: string) => void;
  onKeyDown: (e: React.KeyboardEvent<HTMLTextAreaElement>) => void;
  onSend: () => void;
  pendingAttachments: AttachmentSummary[];
  uploadProgress: string | null;
  uploadError: string | null;
  isUploading: boolean;
  onSelectFiles: (files: File[]) => void;
  onRemovePending: (id: number) => void;
  onPaste: (e: React.ClipboardEvent<HTMLTextAreaElement>) => void;
  onDrop: (e: React.DragEvent<HTMLDivElement>) => void;
  replyTarget: ReplyTarget | null;
  onCancelReply: () => void;
}

export const AgentChatInput: React.FC<Props> = ({
  inputMsg,
  isStreaming,
  demoLocked = false,
  textareaRef,
  onChange,
  onKeyDown,
  onSend,
  pendingAttachments,
  uploadProgress,
  uploadError,
  isUploading,
  onSelectFiles,
  onRemovePending,
  onPaste,
  onDrop,
  replyTarget,
  onCancelReply,
}) => {
  const setUserTyping = useAvatarStore((s) => s.setUserTyping);
  const canSend =
    !demoLocked &&
    !isStreaming &&
    !isUploading &&
    (Boolean(inputMsg.trim()) || pendingAttachments.length > 0);

  useEffect(() => () => setUserTyping(false), [setUserTyping]);

  useEffect(() => {
    if (isStreaming) setUserTyping(false);
  }, [isStreaming, setUserTyping]);

  return (
    <div
      data-chat-input="true"
      data-mascot-rail="chat-divider"
      data-tour-id="agent-chat-input"
      onDragOver={(e) => e.preventDefault()}
      onDrop={onDrop}
      className="p-3 rounded-b-2xl border-t border-[#E6DCCE] dark:border-[#342F2A] bg-[#FAF6F0]/90 dark:bg-[#1B1815]/95 flex flex-col gap-1.5"
    >
      {replyTarget && <ReplyContextBar replyTarget={replyTarget} onCancel={onCancelReply} />}
      <AttachmentTray
        pending={pendingAttachments}
        uploadProgress={uploadProgress}
        uploadError={uploadError}
        disabled={isStreaming || isUploading}
        onSelectFiles={onSelectFiles}
        onRemove={onRemovePending}
      />
      <div className="flex items-end gap-2">
        <textarea
          ref={textareaRef}
          rows={1}
          placeholder="請指示記帳、習慣打卡或排程，或直接貼上/拖曳發票與 PDF..."
          value={inputMsg}
          readOnly={demoLocked}
          onFocus={() => { if (!demoLocked) setUserTyping(true); }}
          onBlur={() => { if (!demoLocked) setUserTyping(false); }}
          onChange={(e) => {
            if (demoLocked) return;
            setUserTyping(true);
            onChange(e.target.value);
          }}
          onKeyDown={onKeyDown}
          onPaste={onPaste}
          disabled={isStreaming}
          className="flex-1 px-4 py-2.5 text-xs rounded-xl border border-[#DFD4C4] dark:border-[#3A342E] bg-[var(--wasat-surface)] focus:outline-none focus:ring-2 focus:ring-[#D97757]/30 resize-none max-h-36 leading-relaxed"
        />
        <button
          type="button"
          onClick={onSend}
          disabled={!canSend}
          className="px-4 py-2.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold text-xs flex items-center gap-1.5 disabled:opacity-50 shadow-sm shrink-0 h-10 transition-colors"
        >
          <Send className="w-3.5 h-3.5" />
          <span>發送</span>
        </button>
      </div>
      <div className="text-[10px] text-[var(--wasat-text-muted)] px-1 font-medium">
        Enter 換行 · Ctrl + Enter 發送 · 支援 Ctrl+V 貼圖與拖曳 PDF
      </div>
    </div>
  );
};
