import { request } from "./client";

export type PolicyCategory = "banter" | "warmth" | "style" | "boundary";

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

export interface PersonCreatePayload {
  name: string;
  aliases?: string[];
  relationship?: string;
  summary?: string;
  notes?: string;
}

export interface PersonUpdatePayload {
  name?: string;
  aliases?: string[];
  relationship?: string;
  summary?: string;
  notes?: string;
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

export interface PolicyCreatePayload {
  policy_key: string;
  category: PolicyCategory;
  instruction: string;
  active?: boolean;
}

export interface PolicyUpdatePayload {
  category?: PolicyCategory;
  instruction?: string;
  active?: boolean;
}

export interface MemoryOverviewResponse {
  latest_brief: MemoryBriefItem | null;
  people: PersonEntityItem[];
  policies: RelationshipPolicyItem[];
}

export interface MemoryExportResponse {
  filename: string;
  markdown: string;
}

const BASE = "/api/v1/memory/consolidation";

export const consolidationApi = {
  getStatus: () => request<ConsolidationStatusResponse>(`${BASE}/status`),

  run: (force = false) =>
    request<ConsolidationRunResponse>(`${BASE}/run?force=${force ? "true" : "false"}`, {
      method: "POST",
    }),

  getOverview: () => request<MemoryOverviewResponse>(`${BASE}/overview`),

  listPeople: () => request<PersonEntityItem[]>(`${BASE}/people`),

  createPerson: (payload: PersonCreatePayload) =>
    request<PersonEntityItem>(`${BASE}/people`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updatePerson: (personId: number, payload: PersonUpdatePayload) =>
    request<PersonEntityItem>(`${BASE}/people/${personId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deletePerson: (personId: number) =>
    request<{ deleted: boolean }>(`${BASE}/people/${personId}`, { method: "DELETE" }),

  listPolicies: () => request<RelationshipPolicyItem[]>(`${BASE}/policies`),

  createPolicy: (payload: PolicyCreatePayload) =>
    request<RelationshipPolicyItem>(`${BASE}/policies`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updatePolicy: (policyId: number, payload: PolicyUpdatePayload) =>
    request<RelationshipPolicyItem>(`${BASE}/policies/${policyId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deletePolicy: (policyId: number) =>
    request<{ deleted: boolean }>(`${BASE}/policies/${policyId}`, { method: "DELETE" }),

  exportMarkdown: () => request<MemoryExportResponse>(`${BASE}/export`),
};
