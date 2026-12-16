import { request } from "./client";

export interface ForgetPlanCounts {
  facts: number;
  people: number;
  policies: number;
  embeddings: number;
  briefs: number;
  uncleanable_messages: number;
  uncleanable_diaries: number;
}

export interface ForgetPlanResponse {
  plan_token: string;
  status: string;
  expires_at: string;
  scope_summary: string;
  counts: ForgetPlanCounts;
  irreversible_notice: string;
  cannot_clean_notice: string;
  writeback_tasks_notice: string;
  confirmation_rule: string;
}

export interface ForgetDeletedCounts {
  facts: number;
  people: number;
  policies: number;
  embeddings: number;
  briefs: number;
}

export interface ForgetExecuteResponse {
  plan_token: string;
  status: string;
  cleaned_verified: boolean;
  tombstone_written: boolean;
  deleted_counts: ForgetDeletedCounts;
  message: string;
}

export interface TombstoneItem {
  id: number;
  scope_summary: string;
  created_at: string;
}

export interface TombstonesListResponse {
  total: number;
  items: TombstoneItem[];
}

const BASE = "/api/v1/memory/consolidation";

export const forgetMemoryApi = {
  plan: (topic: string, keywords: string[] = []) =>
    request<ForgetPlanResponse>(`${BASE}/forget/plan`, {
      method: "POST",
      body: JSON.stringify({ topic, keywords }),
    }),

  execute: (planToken: string, confirmed: boolean) =>
    request<ForgetExecuteResponse>(`${BASE}/forget/execute`, {
      method: "POST",
      body: JSON.stringify({ plan_token: planToken, confirmed }),
    }),

  listTombstones: () => request<TombstonesListResponse>(`${BASE}/tombstones`),
};
