import React, { useRef } from "react";
import { FileText, Loader2, Paperclip, X } from "lucide-react";
import {
  attachmentsApi,
  MAX_TURN_ATTACHMENTS,
  type AttachmentSummary,
} from "@/api/attachments";

interface Props {
  pending: AttachmentSummary[];
  uploadProgress: string | null;
  uploadError: string | null;
  disabled: boolean;
  onSelectFiles: (files: File[]) => void;
  onRemove: (id: number) => void;
}

export const AttachmentTray: React.FC<Props> = ({
  pending,
  uploadProgress,
  uploadError,
  disabled,
  onSelectFiles,
  onRemove,
}) => {
  const inputRef = useRef<HTMLInputElement | null>(null);

  return (
    <div className="space-y-1.5">
      <input
        ref={inputRef}
        type="file"
        accept="image/*,.pdf"
        multiple
        className="hidden"
        onChange={(e) => {
          const picked = Array.from(e.target.files || []);
          e.target.value = "";
          if (picked.length > 0) onSelectFiles(picked);
        }}
      />

      {pending.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {pending.map((att) => (
            <div
              key={att.id}
              className="flex items-center gap-1.5 px-2 py-1 rounded-lg bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-[11px] max-w-[220px]"
            >
              {att.kind === "image" ? (
                <img
                  src={attachmentsApi.getFileUrl(att.id)}
                  alt={att.filename}
                  className="w-6 h-6 rounded object-cover shrink-0"
                />
              ) : (
                <FileText className="w-3.5 h-3.5 text-rose-500 shrink-0" />
              )}
              <span className="truncate text-slate-700 dark:text-slate-200">{att.filename}</span>
              {att.page_range && (
                <span className="text-[10px] text-indigo-500 shrink-0">p.{att.page_range}</span>
              )}
              <button
                type="button"
                onClick={() => onRemove(att.id)}
                className="text-slate-400 hover:text-rose-500 shrink-0"
                title="移除附件"
              >
                <X className="w-3 h-3" />
              </button>
            </div>
          ))}
        </div>
      )}

      {uploadProgress && (
        <div className="flex items-center gap-1.5 text-[11px] text-indigo-600 dark:text-indigo-400">
          <Loader2 className="w-3 h-3 animate-spin" />
          <span>{uploadProgress}</span>
        </div>
      )}

      {uploadError && (
        <div className="text-[11px] text-rose-600 dark:text-rose-400">{uploadError}</div>
      )}

      <div className="flex items-center justify-between gap-2">
        <button
          type="button"
          disabled={disabled}
          onClick={() => inputRef.current?.click()}
          className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-200/70 dark:hover:bg-slate-800 disabled:opacity-50"
          title="附加圖片或 PDF（支援拖曳與 Ctrl+V 貼圖）"
        >
          <Paperclip className="w-3.5 h-3.5" />
          <span>附加圖片 / PDF</span>
        </button>
        {pending.length > 0 && (
          <span
            className={`text-[11px] font-medium tabular-nums px-1.5 py-0.5 rounded-md ${
              pending.length >= MAX_TURN_ATTACHMENTS
                ? "text-amber-700 dark:text-amber-300 bg-amber-100/80 dark:bg-amber-900/30"
                : "text-slate-500 dark:text-slate-400"
            }`}
            title={`單輪最多可附加 ${MAX_TURN_ATTACHMENTS} 個檔案（含 PDF 分片）`}
          >
            {pending.length} / {MAX_TURN_ATTACHMENTS}
          </span>
        )}
      </div>
    </div>
  );
};
