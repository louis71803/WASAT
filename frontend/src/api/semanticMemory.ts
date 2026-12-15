import { request } from "./client";

export type EmbeddingSourceMode = "provider" | "custom";
export type VectorEngineKind = "sqlite-vec" | "python-cosine";

export interface SemanticMemoryStatusResponse {
  enabled: boolean;
  auto_recall_enabled: boolean;
  auto_recall_top_k: number;
  auto_recall_min_score: number;
  source_mode: EmbeddingSourceMode;
  provider_id: number | null;
  embedding_model: string;
  custom_base_url: string;
  custom_api_key_masked: string;
  vector_engine: VectorEngineKind;
  sqlite_vec_available: boolean;
  indexed_messages: number;
  indexed_diaries: number;
  mismatched_count: number;
  last_indexed_at: string | null;
  last_error: string | null;
}

export interface SemanticMemoryConfigUpdate {
  enabled?: boolean;
  auto_recall_enabled?: boolean;
  auto_recall_top_k?: number;
  auto_recall_min_score?: number;
  source_mode?: EmbeddingSourceMode;
  provider_id?: number;
  embedding_model?: string;
  custom_base_url?: string;
  custom_api_key?: string;
}

export interface SemanticTestRequest {
  source_mode?: EmbeddingSourceMode;
  provider_id?: number;
  embedding_model?: string;
  custom_base_url?: string;
  custom_api_key?: string;
}

export interface SemanticTestResponse {
  ok: boolean;
  dimensions: number | null;
  latency_ms: number;
  message: string;
}

export interface SemanticReindexResponse {
  indexed_messages: number;
  indexed_diaries: number;
  skipped: number;
  errors: string[];
}

export interface SemanticClearResponse {
  deleted: number;
}

export const semanticMemoryApi = {
  getStatus: () =>
    request<SemanticMemoryStatusResponse>("/api/v1/agent/memory/semantic/status"),

  updateConfig: (data: SemanticMemoryConfigUpdate) =>
    request<SemanticMemoryStatusResponse>("/api/v1/agent/memory/semantic/config", {
      method: "PUT",
      body: JSON.stringify(data),
    }),

  testConnection: (override?: SemanticTestRequest) =>
    request<SemanticTestResponse>("/api/v1/agent/memory/semantic/test", {
      method: "POST",
      body: override ? JSON.stringify(override) : undefined,
    }),

  reindex: (fullRebuild = false) =>
    request<SemanticReindexResponse>("/api/v1/agent/memory/semantic/reindex", {
      method: "POST",
      body: JSON.stringify({ full_rebuild: fullRebuild }),
    }),

  clearIndex: () =>
    request<SemanticClearResponse>("/api/v1/agent/memory/semantic/index", {
      method: "DELETE",
    }),
};
