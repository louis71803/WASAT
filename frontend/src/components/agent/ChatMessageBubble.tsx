import React from "react";
import { FileText, Pin, User, Wrench } from "lucide-react";
import type { ToolExecutionCard } from "@/api/agent";
import { attachmentsApi, type AttachmentSummary } from "@/api/attachments";
import { SimpleMarkdown } from "@/components/common/SimpleMarkdown";

const CATEGORY_LABELS: Record<string, string> = {
  receipt_invoice: "發票",
  schedule_poster: "海報",
  document_study: "文件",
  screenshot_ui: "截圖",
  personal_photo: "照片",
  other: "其他",
};

interface BubbleProps {
  role: string;
  content: string;
  isStreaming?: boolean;
  attachments?: AttachmentSummary[];
  onTogglePinAttachment?: (att: AttachmentSummary) => void;
}

function splitAssistantBubbles(content: string): string[] {
  if (!content.includes("|||")) {
    return [content];
  }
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

export const ChatMessageBubble: React.FC<BubbleProps> = ({
  role,
  content,
  isStreaming = false,
  attachments,
  onTogglePinAttachment,
}) => {
  const isUser = role === "user";

  if (isUser) {
    return (
      <div className="flex gap-3 justify-end">
        <div className="max-w-[80%] space-y-1.5 flex flex-col items-end">
          {attachments && attachments.length > 0 && (
            <div className="flex flex-wrap justify-end gap-1.5">
              {attachments.map((att) => {
                const fileUrl = att.file_url || attachmentsApi.getFileUrl(att.id);
                const catLabel = CATEGORY_LABELS[att.file_category] || "其他";
                const isDeleted = Boolean(att.file_deleted_at);
                return (
                  <div
                    key={att.id}
                    className="rounded-xl border border-[#E5DDD0] dark:border-[#342F2A] bg-[#FFFDF9] dark:bg-[#26221F] p-1.5 text-[11px] text-[var(--wasat-text)] flex items-center gap-2 max-w-[260px]"
                  >
                    {att.kind === "image" && !isDeleted ? (
                      <a href={fileUrl} target="_blank" rel="noreferrer" className="shrink-0">
                        <img
                          src={fileUrl}
                          alt={att.filename}
                          className="w-10 h-10 rounded-lg object-cover border border-[#E5DDD0] dark:border-[#342F2A]"
                        />
                      </a>
                    ) : (
                      <FileText className="w-4 h-4 text-rose-500 shrink-0" />
                    )}
                    <div className="min-w-0 flex-1">
                      <div className="truncate font-medium">{att.filename}</div>
                      <div className="flex items-center gap-1 text-[10px] text-[var(--wasat-text-muted)]">
                        <span className="px-1 py-0.5 rounded bg-[#F3ECE1] dark:bg-[#332D28] text-[var(--wasat-text-muted)]">
                          {catLabel}
                        </span>
                        {att.page_range && <span>p.{att.page_range}</span>}
                        {isDeleted && <span>原檔已清理・文字已保留</span>}
                      </div>
                    </div>
                    {onTogglePinAttachment && (
                      <button
                        type="button"
                        onClick={() => onTogglePinAttachment(att)}
                        className={`p-1 rounded-md shrink-0 ${
                          att.is_pinned
                            ? "text-amber-500 bg-amber-50 dark:bg-amber-900/30"
                            : "text-[var(--wasat-text-muted)] hover:text-amber-500"
                        }`}
                        title={att.is_pinned ? "已釘選保護（點擊取消）" : "釘選保護（永不自動刪除）"}
                      >
                        <Pin className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
          )}
          {content.trim() && (
            <div className="rounded-2xl p-3.5 text-xs space-y-1 bg-[#D97757] dark:bg-[#C86B4C] text-white rounded-br-none shadow-sm">
              <p className="whitespace-pre-wrap leading-relaxed">{content}</p>
            </div>
          )}
        </div>
        <div className="w-7 h-7 rounded-xl bg-[#EDE5D9] dark:bg-[#332D28] text-[var(--wasat-text)] flex items-center justify-center shrink-0">
          <User className="w-4 h-4" />
        </div>
      </div>
    );
  }

  const bubbles = content.trim() ? splitAssistantBubbles(content) : [];
  const hasAttachments = Boolean(attachments && attachments.length > 0);

  return (
    <div className="space-y-1.5">
      {bubbles.map((bubbleText, idx) => (
        <div key={idx} className="flex justify-start">
          <div
            className={`max-w-[85%] rounded-2xl p-3.5 text-xs space-y-1 bg-[#F5EFE6] dark:bg-[#26221F] text-[var(--wasat-text)] rounded-bl-none border border-[#E5DDD0] dark:border-[#342F2A] ${
              isStreaming && idx === bubbles.length - 1 ? "ring-1 ring-[#D97757]/25" : ""
            }`}
          >
            <SimpleMarkdown content={bubbleText} />
          </div>
        </div>
      ))}
      {hasAttachments && attachments && (
        <div className="flex flex-wrap justify-start gap-2 pt-0.5">
          {attachments.map((att) => {
            const fileUrl = att.file_url || attachmentsApi.getFileUrl(att.id);
            const catLabel = CATEGORY_LABELS[att.file_category] || "其他";
            const isDeleted = Boolean(att.file_deleted_at);
            if (att.kind === "image" && !isDeleted) {
              return (
                <div
                  key={att.id}
                  className="rounded-2xl p-1.5 bg-[#FAF6F0] dark:bg-[#26221F] border border-[#E5DDD0] dark:border-[#342F2A] shadow-sm space-y-1.5 max-w-[276px]"
                >
                  <a href={fileUrl} target="_blank" rel="noreferrer" className="block">
                    <img
                      src={fileUrl}
                      alt={att.filename}
                      className="max-w-[260px] max-h-[240px] rounded-xl object-cover cursor-zoom-in border border-[#E5DDD0] dark:border-[#342F2A] shadow-sm block"
                    />
                  </a>
                  <div className="flex items-center justify-between gap-1.5 px-1">
                    <div className="min-w-0 flex items-center gap-1.5">
                      <span className="text-[10px] px-1.5 py-0.5 rounded bg-[#EFE7DB] dark:bg-[#332D28] text-[var(--wasat-text-muted)] shrink-0">
                        {catLabel}
                      </span>
                      <span className="text-[11px] font-medium text-[var(--wasat-text)] truncate" title={att.filename}>
                        {att.filename}
                      </span>
                    </div>
                    {onTogglePinAttachment && (
                      <button
                        type="button"
                        onClick={() => onTogglePinAttachment(att)}
                        className={`p-1 rounded-md shrink-0 transition-colors ${
                          att.is_pinned
                            ? "text-amber-500 bg-amber-50 dark:bg-amber-900/30"
                            : "text-[var(--wasat-text-muted)] hover:text-amber-500"
                        }`}
                        title={att.is_pinned ? "已釘選保護（點擊取消）" : "釘選保護（永不自動刪除）"}
                      >
                        <Pin className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>
                </div>
              );
            }
            return (
              <div
                key={att.id}
                className="rounded-full pl-3 pr-2 py-1.5 bg-[#FAF6F0] dark:bg-[#26221F] border border-[#E5DDD0] dark:border-[#342F2A] shadow-sm flex items-center gap-2 max-w-[280px]"
              >
                <FileText className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D] shrink-0" />
                {isDeleted ? (
                  <span className="text-[11px] text-[var(--wasat-text-muted)] truncate">
                    {att.filename}（原檔已清理）
                  </span>
                ) : (
                  <a
                    href={fileUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="text-[11px] font-semibold text-[var(--wasat-text)] hover:text-[#D97757] dark:hover:text-[#E88D6D] truncate underline-offset-2 hover:underline"
                  >
                    {att.filename}
                  </a>
                )}
                <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-[#EFE7DB] dark:bg-[#332D28] text-[var(--wasat-text-muted)] shrink-0">
                  {att.page_range ? `p.${att.page_range}` : catLabel}
                </span>
                {onTogglePinAttachment && (
                  <button
                    type="button"
                    onClick={() => onTogglePinAttachment(att)}
                    className={`p-1 rounded-full shrink-0 transition-colors ${
                      att.is_pinned
                        ? "text-amber-500 bg-amber-50 dark:bg-amber-900/30"
                        : "text-[var(--wasat-text-muted)] hover:text-amber-500"
                    }`}
                    title={att.is_pinned ? "已釘選保護（點擊取消）" : "釘選保護（永不自動刪除）"}
                  >
                    <Pin className="w-3 h-3" />
                  </button>
                )}
              </div>
            );
          })}
        </div>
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
