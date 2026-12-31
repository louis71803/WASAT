import { ApiError, extractResponseErrorDetail, request } from "@/api/client";

export type SnapshotKind = "auto" | "pre_restore";

export interface SnapshotInfo {
  filename: string;
  size_bytes: number;
  created_at: string;
  kind: SnapshotKind;
}

export interface BackupStatusResponse {
  db_size_bytes: number;
  stickers_count: number;
  stickers_size_bytes: number;
  attachments_count: number;
  attachments_size_bytes: number;
  snapshots: SnapshotInfo[];
  retention_count: number;
}

export interface RestoreResponse {
  ok: boolean;
  pre_restore_snapshot: string;
  restored_stickers: number;
  restored_attachments: number;
  secrets_decryptable: boolean;
  warning: string | null;
  message: string;
}

export interface BackupExportOptions {
  includeSecrets: boolean;
  includeAttachments: boolean;
}

function parseDownloadFilename(headerValue: string | null): string {
  if (!headerValue) return "wasat-backup.zip";
  const utf8Match = /filename\*=UTF-8''([^;]+)/i.exec(headerValue);
  if (utf8Match?.[1]) {
    try {
      return decodeURIComponent(utf8Match[1].trim());
    } catch {
      return utf8Match[1].trim();
    }
  }
  const plainMatch = /filename="?([^";]+)"?/i.exec(headerValue);
  return plainMatch?.[1]?.trim() || "wasat-backup.zip";
}

export const backupApi = {
  getStatus: () => request<BackupStatusResponse>("/api/v1/backup/status"),

  createSnapshot: () =>
    request<SnapshotInfo>("/api/v1/backup/snapshot", { method: "POST" }),

  exportZip: async ({ includeSecrets, includeAttachments }: BackupExportOptions): Promise<string> => {
    const params = new URLSearchParams({
      include_secrets: String(includeSecrets),
      include_attachments: String(includeAttachments),
    });
    const res = await fetch(`/api/v1/backup/export?${params.toString()}`, {
      method: "POST",
    });
    if (!res.ok) {
      const detail = await extractResponseErrorDetail(res);
      throw new ApiError(res.status, detail || `匯出備份失敗 (HTTP ${res.status})`, undefined, detail);
    }
    const blob = await res.blob();
    const filename = parseDownloadFilename(res.headers.get("Content-Disposition"));
    const url = URL.createObjectURL(blob);
    try {
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
    } finally {
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    }
    return filename;
  },

  restoreFile: (file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return request<RestoreResponse>("/api/v1/backup/restore", {
      method: "POST",
      body: formData,
    });
  },

  restoreSnapshot: (filename: string) =>
    request<RestoreResponse>(
      `/api/v1/backup/snapshots/${encodeURIComponent(filename)}/restore`,
      { method: "POST" }
    ),
};
