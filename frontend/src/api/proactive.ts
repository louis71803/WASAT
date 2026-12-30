import { request } from "./client";

export interface ProactiveConfigResponse {
  proactive_enabled: boolean;
  feature_proactive_enabled: boolean;
  feature_reviews_enabled: boolean;
  quiet_start: string;
  quiet_end: string;
  worker_provider_id: number | null;
  desk_whitelist_keywords: string;
  open_loop_opportunistic_care_enabled?: boolean;
  last_llm_error?: string | null;
}

export interface ProactiveConfigUpdate {
  proactive_enabled?: boolean;
  quiet_start?: string;
  quiet_end?: string;
  worker_provider_id?: number | null;
  desk_whitelist_keywords?: string;
  open_loop_opportunistic_care_enabled?: boolean;
}

export interface ProactiveRuleResponse {
  id: number;
  name: string;
  rule_type: string;
  trigger_type: string;
  interval_minutes: number | null;
  time_of_day: string | null;
  day_of_week: string | null;
  day_of_month: number | null;
  cron_expr: string | null;
  prompt_hint: string;
  enabled: boolean;
  desk_only: boolean;
  last_triggered_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ProactiveRuleCreate {
  name: string;
  rule_type?: string;
  trigger_type?: string;
  interval_minutes?: number | null;
  time_of_day?: string | null;
  day_of_week?: string | null;
  day_of_month?: number | null;
  cron_expr?: string | null;
  prompt_hint?: string;
  enabled?: boolean;
  desk_only?: boolean;
}

export interface ProactiveRuleUpdate {
  name?: string;
  rule_type?: string;
  trigger_type?: string;
  interval_minutes?: number | null;
  time_of_day?: string | null;
  day_of_week?: string | null;
  day_of_month?: number | null;
  cron_expr?: string | null;
  prompt_hint?: string;
  enabled?: boolean;
  desk_only?: boolean;
}

export interface ProactiveTriggerResponse {
  status: "triggered" | "skipped";
  reason: string;
  skipped_reason?: string | null;
  rule_id: number;
  rule_name: string;
  notification_id?: number | null;
  conversation_id: number | null;
  message_id: number | null;
  content: string;
}

export const proactiveApi = {
  getConfig: () => request<ProactiveConfigResponse>("/api/v1/proactive/config"),

  updateConfig: (data: ProactiveConfigUpdate) =>
    request<ProactiveConfigResponse>("/api/v1/proactive/config", {
      method: "PUT",
      body: JSON.stringify(data),
    }),

  listRules: () => request<ProactiveRuleResponse[]>("/api/v1/proactive/rules"),

  createRule: (data: ProactiveRuleCreate) =>
    request<ProactiveRuleResponse>("/api/v1/proactive/rules", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  updateRule: (id: number, data: ProactiveRuleUpdate) =>
    request<ProactiveRuleResponse>(`/api/v1/proactive/rules/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),

  deleteRule: (id: number) =>
    request<void>(`/api/v1/proactive/rules/${id}`, {
      method: "DELETE",
    }),

  triggerRule: (id: number, force = true) =>
    request<ProactiveTriggerResponse>(`/api/v1/proactive/rules/${id}/trigger?force=${force}`, {
      method: "POST",
    }),
};
