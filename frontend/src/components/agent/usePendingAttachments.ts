import { useState, useCallback, useEffect, useRef } from "react";
import {
  attachmentsApi,
  MAX_TURN_ATTACHMENTS,
  type AttachmentSummary,
} from "@/api/attachments";
import { prepareFilesForUpload } from "@/utils/pdfSplitter";

const ATTACHMENT_LIMIT_NOTICE = `單輪最多可附加 ${MAX_TURN_ATTACHMENTS} 個檔案（含 PDF 分片），請先送出這一批或移除部分附件。`;

export function usePendingAttachments(activeConvId: number | null) {
  const [pendingAttachments, setPendingAttachments] = useState<AttachmentSummary[]>([]);
  const [uploadProgress, setUploadProgress] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const pendingCountRef = useRef(0);

  useEffect(() => {
    pendingCountRef.current = pendingAttachments.length;
  }, [pendingAttachments]);

  const addFiles = useCallback(
    async (files: File[]) => {
      if (files.length === 0) return;
      if (
        pendingCountRef.current >= MAX_TURN_ATTACHMENTS ||
        pendingCountRef.current + files.length > MAX_TURN_ATTACHMENTS
      ) {
        setUploadError(ATTACHMENT_LIMIT_NOTICE);
        return;
      }
      setUploadError(null);
      setIsUploading(true);
      try {
        const prepared = await prepareFilesForUpload(files, (msg) => setUploadProgress(msg));
        if (pendingCountRef.current + prepared.length > MAX_TURN_ATTACHMENTS) {
          setUploadError(ATTACHMENT_LIMIT_NOTICE);
          return;
        }
        const uploaded: AttachmentSummary[] = [];
        for (let i = 0; i < prepared.length; i += 1) {
          const item = prepared[i];
          setUploadProgress(
            prepared.length > 1
              ? `正在上傳附件 (${i + 1}/${prepared.length})：${item.file.name}`
              : `正在上傳：${item.file.name}`
          );
          const saved = await attachmentsApi.upload(item.file, {
            conversationId: activeConvId,
            batchGroupId: item.batchGroupId,
            chunkIndex: item.chunkIndex,
            chunkTotal: item.chunkTotal,
            pageRange: item.pageRange,
          });
          uploaded.push(saved);
        }
        pendingCountRef.current += uploaded.length;
        setPendingAttachments((prev) => [...prev, ...uploaded]);
      } catch (err) {
        setUploadError(err instanceof Error ? err.message : "附件處理或上傳失敗");
      } finally {
        setUploadProgress(null);
        setIsUploading(false);
      }
    },
    [activeConvId]
  );

  const removePending = useCallback(async (id: number) => {
    setPendingAttachments((prev) => {
      const next = prev.filter((item) => item.id !== id);
      pendingCountRef.current = next.length;
      return next;
    });
    setUploadError(null);
    await attachmentsApi.remove(id).catch(() => undefined);
  }, []);

  const clearPending = useCallback(() => {
    pendingCountRef.current = 0;
    setPendingAttachments([]);
    setUploadError(null);
  }, []);

  const handlePaste = useCallback(
    (e: React.ClipboardEvent<HTMLTextAreaElement>) => {
      const items = Array.from(e.clipboardData?.items || []);
      const files: File[] = [];
      for (const item of items) {
        if (item.kind === "file") {
          const f = item.getAsFile();
          if (f && (f.type.startsWith("image/") || f.type === "application/pdf")) {
            files.push(f);
          }
        }
      }
      if (files.length > 0) {
        e.preventDefault();
        void addFiles(files);
      }
    },
    [addFiles]
  );

  const handleDrop = useCallback(
    (e: React.DragEvent<HTMLDivElement>) => {
      e.preventDefault();
      const files = Array.from(e.dataTransfer?.files || []).filter(
        (f) =>
          f.type.startsWith("image/") ||
          f.type === "application/pdf" ||
          f.name.toLowerCase().endsWith(".pdf")
      );
      if (files.length > 0) {
        void addFiles(files);
      }
    },
    [addFiles]
  );

  return {
    pendingAttachments,
    uploadProgress,
    uploadError,
    isUploading,
    addFiles,
    removePending,
    clearPending,
    handlePaste,
    handleDrop,
  };
}
