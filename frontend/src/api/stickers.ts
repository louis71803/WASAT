import { extractResponseErrorDetail, request } from "./client";

export type StickerFrequencyMode = "adaptive" | "low" | "lively" | "on_demand" | "off";
export type StickerOnlineProvider = "none" | "giphy" | "klipy";
export type StickerContentFilter = "off" | "medium" | "strict";
export type StickerSource = "collected" | "custom" | "official" | "online_gif";

export interface MessageSticker {
  sticker_id?: number | null;
  source: StickerSource | string;
  title: string;
  url: string;
  mime_type: string;
  local_path?: string | null;
}

export interface StickerConfigResponse {
  enabled: boolean;
  frequency_mode: StickerFrequencyMode;
  auto_collect_enabled: boolean;
  user_ema: number;
  turns_since_last: number;
  effective_tier: string;
  online_provider: StickerOnlineProvider;
  online_api_key_masked: string;
  has_online_api_key: boolean;
  online_content_filter: StickerContentFilter;
  last_online_error?: string | null;
}

export interface StickerOnlineTestRequest {
  provider?: StickerOnlineProvider;
  api_key?: string;
  content_filter?: StickerContentFilter;
  query?: string;
}

export interface StickerOnlineTestResponse {
  ok: boolean;
  provider: string;
  latency_ms: number;
  sample_url: string | null;
  sample_title: string;
  message: string;
}

export interface StickerConfigUpdate {
  enabled?: boolean;
  frequency_mode?: StickerFrequencyMode;
  auto_collect_enabled?: boolean;
  online_provider?: StickerOnlineProvider;
  online_api_key?: string;
  online_content_filter?: StickerContentFilter;
}

export interface StickerAssetItem {
  id: number;
  source: "collected" | "custom" | "official";
  filename: string;
  mime_type: string;
  storage_path: string;
  url: string;
  tags: string[];
  moods: string[];
  origin_attachment_id?: number | null;
  use_count: number;
  last_used_at?: string | null;
  enabled: boolean;
  created_at: string;
}

export interface StickerListResponse {
  stickers: StickerAssetItem[];
  ema: number;
  turns_since_last: number;
  effective_tier: string;
}

export interface StickerPatchRequest {
  tags?: string[];
  moods?: string[];
  enabled?: boolean;
}

export const stickersApi = {
  getConfig: () => request<StickerConfigResponse>("/api/v1/stickers/config"),

  updateConfig: (payload: StickerConfigUpdate) =>
    request<StickerConfigResponse>("/api/v1/stickers/config", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  testOnline: (payload?: StickerOnlineTestRequest) =>
    request<StickerOnlineTestResponse>("/api/v1/stickers/test-online", {
      method: "POST",
      body: JSON.stringify(payload ?? {}),
    }),

  listStickers: (source?: string) =>
    request<StickerListResponse>(
      source ? `/api/v1/stickers?source=${encodeURIComponent(source)}` : "/api/v1/stickers"
    ),

  uploadSticker: async (
    file: File,
    tags?: string[],
    moods?: string[]
  ): Promise<StickerAssetItem> => {
    const form = new FormData();
    form.append("file", file);
    if (tags && tags.length > 0) form.append("tags", tags.join(","));
    if (moods && moods.length > 0) form.append("moods", moods.join(","));
    const res = await fetch("/api/v1/stickers/upload", {
      method: "POST",
      body: form,
    });
    if (!res.ok) {
      const detail = await extractResponseErrorDetail(res);
      throw new Error(detail || `Upload failed: HTTP ${res.status}`);
    }
    return (await res.json()) as StickerAssetItem;
  },

  patchSticker: (id: number, payload: StickerPatchRequest) =>
    request<StickerAssetItem>(`/api/v1/stickers/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteSticker: (id: number) =>
    request<{ deleted: boolean }>(`/api/v1/stickers/${id}`, {
      method: "DELETE",
    }),
};
