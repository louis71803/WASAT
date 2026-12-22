import React from "react";
import { Bot, FileText, Pin, User, Wrench } from "lucide-react";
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
                    className="rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 p-1.5 text-[11px] text-slate-700 dark:text-slate-200 flex items-center gap-2 max-w-[260px]"
                  >
                    {att.kind === "image" && !isDeleted ? (
                      <a href={fileUrl} target="_blank" rel="noreferrer" className="shrink-0">
                        <img
                          src={fileUrl}
                          alt={att.filename}
                          className="w-10 h-10 rounded-lg object-cover border border-slate-200 dark:border-slate-700"
                        />
                      </a>
                    ) : (
                      <FileText className="w-4 h-4 text-rose-500 shrink-0" />
                    )}
                    <div className="min-w-0 flex-1">
                      <div className="truncate font-medium">{att.filename}</div>
                      <div className="flex items-center gap-1 text-[10px] text-slate-400">
                        <span className="px-1 py-0.5 rounded bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300">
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
                            : "text-slate-400 hover:text-amber-500"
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
        <div className="w-7 h-7 rounded-xl bg-slate-200 dark:bg-slate-700 flex items-center justify-center shrink-0">
          <User className="w-4 h-4" />
        </div>
      </div>
    );
  }

  const bubbles = splitAssistantBubbles(content);

  return (
    <div className="space-y-1.5">
      {bubbles.map((bubbleText, idx) => (
        <div key={idx} className="flex gap-3 justify-start">
          {idx === 0 ? (
            <div
              className={`w-7 h-7 rounded-xl bg-[#D97757] dark:bg-[#E88D6D] text-white flex items-center justify-center shrink-0 ${
                isStreaming ? "animate-pulse" : ""
              }`}
            >
              <Bot className="w-4 h-4" />
            </div>
          ) : (
            <div className="w-7 shrink-0" />
          )}
          <div className="max-w-[80%] rounded-2xl p-3.5 text-xs space-y-1 bg-slate-100 dark:bg-slate-800 text-slate-900 dark:text-slate-100 rounded-bl-none border border-slate-200 dark:border-slate-700/60">
            <SimpleMarkdown content={bubbleText} />
          </div>
        </div>
      ))}
    </div>
  );
};

interface ToolCardProps {
  tool: ToolExecutionCard;
}

export const DevToolDebugCard: React.FC<ToolCardProps> = ({ tool }) => (
  <div className="bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-xl p-2.5 text-[11px] font-mono space-y-1">
    <div className="flex items-center gap-1.5 text-[#D97757] dark:text-[#E88D6D] font-bold">
      <Wrench className="w-3.5 h-3.5" />
      <span>Tool: {tool.tool_name}</span>
    </div>
    <div className="text-slate-500 truncate">Args: {JSON.stringify(tool.arguments)}</div>
  </div>
);
