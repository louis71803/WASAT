import { request } from "./client";

export interface ConsolidationStatusResponse {
  enabled: boolean;
  running: boolean;
  last_run_at: string | null;
  watermark_message_id: number;
  pending_messages: number;
  pending_signals: number;
  cooldown_hours: number;
  min_new_messages: number;
}

export interface ConsolidationRunResponse {
  status: "completed" | "skipped" | "error";
  reason: string;
  digest_created: boolean;
  facts_upserted: number;
  people_upserted: number;
  policies_upserted: number;
  brief_updated: boolean;
  signals_processed: number;
  new_watermark_message_id: number;
}

export interface MemoryBriefItem {
  id: number;
  brief_md: string;
  watermark_message_id: number;
  signals_processed: number;
  created_at: string;
}

export interface PersonEntityItem {
  id: number;
  name: string;
  aliases: string[];
  relationship: string;
  summary: string;
  notes: string;
  source: string;
  updated_at: string;
}

export interface RelationshipPolicyItem {
  id: number;
  policy_key: string;
  category: string;
  instruction: string;
  source: string;
  confidence: number;
  active: boolean;
  updated_at: string;
}

export interface MemoryOverviewResponse {
  latest_brief: MemoryBriefItem | null;
  people: PersonEntityItem[];
  policies: RelationshipPolicyItem[];
}

export const consolidationApi = {
  getStatus: () =>
    request<ConsolidationStatusResponse>("/api/v1/memory/consolidation/status"),

  run: (force = false) =>
    request<ConsolidationRunResponse>(
      `/api/v1/memory/consolidation/run?force=${force ? "true" : "false"}`,
      { method: "POST" }
    ),

  getOverview: () =>
    request<MemoryOverviewResponse>("/api/v1/memory/consolidation/overview"),
};
