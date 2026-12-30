import { request } from "./client";

export const MAX_TURN_ATTACHMENTS = 10;

export type AttachmentCategory =
  | "receipt_invoice"
  | "schedule_poster"
  | "document_study"
  | "screenshot_ui"
  | "personal_photo"
  | "meme_sticker"
  | "other";

export interface AttachmentSummary {
  id: number;
  conversation_id?: number | null;
  message_id?: number | null;
  filename: string;
  mime_type: string;
  kind: "image" | "pdf" | string;
  file_category: AttachmentCategory | string;
  file_size: number;
  storage_path?: string;
  batch_group_id?: string | null;
  chunk_index?: number | null;
  chunk_total?: number | null;
  page_range?: string | null;
  extracted_text?: string | null;
  is_pinned: boolean;
  pin_reason?: string | null;
  expires_at?: string;
  file_deleted_at?: string | null;
  created_at?: string;
  file_url: string;
}

export interface AttachmentUploadOptions {
  conversationId?: number | null;
  batchGroupId?: string;
  chunkIndex?: number;
  chunkTotal?: number;
  pageRange?: string;
}

export interface AttachmentPatchRequest {
  is_pinned?: boolean;
  pin_reason?: string;
  file_category?: AttachmentCategory;
}

export interface AttachmentCleanupResponse {
  purged_count: number;
  freed_bytes: number;
}

export const attachmentsApi = {
  upload: (file: File, opts: AttachmentUploadOptions = {}) => {
    const form = new FormData();
    form.append("file", file);
    if (opts.conversationId != null) form.append("conversation_id", String(opts.conversationId));
    if (opts.batchGroupId) form.append("batch_group_id", opts.batchGroupId);
    if (opts.chunkIndex != null) form.append("chunk_index", String(opts.chunkIndex));
    if (opts.chunkTotal != null) form.append("chunk_total", String(opts.chunkTotal));
    if (opts.pageRange) form.append("page_range", opts.pageRange);
    return request<AttachmentSummary>("/api/v1/agent/attachments", {
      method: "POST",
      body: form,
    });
  },

  list: (params: {
    conversationId?: number;
    category?: AttachmentCategory;
    pinnedOnly?: boolean;
    limit?: number;
  } = {}) => {
    const qs = new URLSearchParams();
    if (params.conversationId != null) qs.set("conversation_id", String(params.conversationId));
    if (params.category) qs.set("category", params.category);
    if (params.pinnedOnly) qs.set("pinned_only", "true");
    if (params.limit != null) qs.set("limit", String(params.limit));
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<AttachmentSummary[]>(`/api/v1/agent/attachments${suffix}`);
  },

  getFileUrl: (attachmentId: number) => `/api/v1/agent/attachments/${attachmentId}/file`,

  patch: (attachmentId: number, data: AttachmentPatchRequest) =>
    request<AttachmentSummary>(`/api/v1/agent/attachments/${attachmentId}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),

  remove: (attachmentId: number) =>
    request<void>(`/api/v1/agent/attachments/${attachmentId}`, {
      method: "DELETE",
    }),

  cleanup: () =>
    request<AttachmentCleanupResponse>("/api/v1/agent/attachments/cleanup", {
      method: "POST",
    }),
};
