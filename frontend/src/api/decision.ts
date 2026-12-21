import { request } from "./client";

export interface DecisionConfigResponse {
  role_configured: boolean;
  effective_model: string;
  turn_router_enabled: boolean;
  forget_gate_enabled: boolean;
  schedule_guard_enabled: boolean;
}

export interface DecisionConfigUpdate {
  turn_router_enabled?: boolean;
  forget_gate_enabled?: boolean;
  schedule_guard_enabled?: boolean;
}

export interface DecisionTraceItem {
  gate: "turn_router" | "forget_gate" | "schedule_guard";
  latency_ms: number;
  summary: string;
  fallback: boolean;
  created_at: string;
}

export const decisionApi = {
  getConfig: () => request<DecisionConfigResponse>("/api/v1/decision/config"),

  updateConfig: (payload: DecisionConfigUpdate) =>
    request<DecisionConfigResponse>("/api/v1/decision/config", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  getRecentTraces: () => request<DecisionTraceItem[]>("/api/v1/decision/recent"),
};
