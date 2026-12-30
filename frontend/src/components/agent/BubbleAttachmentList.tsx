import React from "react";
import { FileText, Pin } from "lucide-react";
import { attachmentsApi, type AttachmentSummary } from "@/api/attachments";
import { BubbleHoverToolbar } from "@/components/agent/BubbleActionChrome";

const CATEGORY_LABELS: Record<string, string> = {
  receipt_invoice: "發票",
  schedule_poster: "海報",
  document_study: "文件",
  screenshot_ui: "截圖",
  personal_photo: "照片",
  meme_sticker: "梗圖/貼圖",
  other: "其他",
};

interface BubbleAttachmentListProps {
  variant: "user" | "assistant";
  attachments: AttachmentSummary[];
  canReply: boolean;
  onReplySnippet: (snippet: string) => void;
  onCopySnippet: (snippet: string) => void;
  onContextMenuSnippet: (e: React.MouseEvent, snippet: string) => void;
  onTogglePinAttachment?: (att: AttachmentSummary) => void;
}

export const BubbleAttachmentList: React.FC<BubbleAttachmentListProps> = ({
  variant,
  attachments,
  canReply,
  onReplySnippet,
  onCopySnippet,
  onContextMenuSnippet,
  onTogglePinAttachment,
}) => {
  if (variant === "user") {
    return (
      <div className="flex flex-wrap justify-end gap-1.5">
        {attachments.map((att) => {
          const fileUrl = att.file_url || attachmentsApi.getFileUrl(att.id);
          const catLabel = CATEGORY_LABELS[att.file_category] || "其他";
          const isDeleted = Boolean(att.file_deleted_at);
          const attSnippet = `[附件：${att.filename}]`;
          return (
            <div
              key={att.id}
              onContextMenu={(e) => onContextMenuSnippet(e, attSnippet)}
              className="group/bubble relative rounded-xl border border-[#E5DDD0] dark:border-[#342F2A] bg-[#FFFDF9] dark:bg-[#26221F] p-1.5 text-[11px] text-[var(--wasat-text)] flex items-center gap-2 max-w-[260px]"
            >
              <BubbleHoverToolbar
                canReply={canReply}
                canCopy
                onReply={() => onReplySnippet(attSnippet)}
                onCopy={() => onCopySnippet(attSnippet)}
              />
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
    );
  }

  return (
    <div className="flex flex-wrap justify-start gap-2 pt-0.5">
      {attachments.map((att) => {
        const fileUrl = att.file_url || attachmentsApi.getFileUrl(att.id);
        const catLabel = CATEGORY_LABELS[att.file_category] || "其他";
        const isDeleted = Boolean(att.file_deleted_at);
        const attSnippet = `[附件：${att.filename}]`;
        if (att.kind === "image" && !isDeleted) {
          return (
            <div
              key={att.id}
              onContextMenu={(e) => onContextMenuSnippet(e, attSnippet)}
              className="group/bubble relative rounded-2xl p-1.5 bg-[#FAF6F0] dark:bg-[#26221F] border border-[#E5DDD0] dark:border-[#342F2A] shadow-sm space-y-1.5 max-w-[276px]"
            >
              <BubbleHoverToolbar
                canReply={canReply}
                canCopy
                onReply={() => onReplySnippet(attSnippet)}
                onCopy={() => onCopySnippet(attSnippet)}
              />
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
            onContextMenu={(e) => onContextMenuSnippet(e, attSnippet)}
            className="group/bubble relative rounded-full pl-3 pr-2 py-1.5 bg-[#FAF6F0] dark:bg-[#26221F] border border-[#E5DDD0] dark:border-[#342F2A] shadow-sm flex items-center gap-2 max-w-[280px]"
          >
            <BubbleHoverToolbar
              canReply={canReply}
              canCopy
              onReply={() => onReplySnippet(attSnippet)}
              onCopy={() => onCopySnippet(attSnippet)}
            />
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
  );
};
