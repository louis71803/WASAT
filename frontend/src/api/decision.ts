import { request } from "./client";

export type DecisionApiProtocol = "auto" | "systemone" | "chat_json";
export type EffectiveDecisionProtocol = "systemone" | "chat_json";

export interface DecisionConfigResponse {
  role_configured: boolean;
  effective_model: string;
  api_protocol: DecisionApiProtocol;
  effective_protocol: EffectiveDecisionProtocol;
  turn_router_enabled: boolean;
  forget_gate_enabled: boolean;
  schedule_guard_enabled: boolean;
  avatar_director_enabled: boolean;
}

export interface DecisionConfigUpdate {
  api_protocol?: DecisionApiProtocol;
  turn_router_enabled?: boolean;
  forget_gate_enabled?: boolean;
  schedule_guard_enabled?: boolean;
  avatar_director_enabled?: boolean;
}

export interface DecisionTraceItem {
  gate: "turn_router" | "forget_gate" | "schedule_guard" | "avatar_director";
  latency_ms: number;
  summary: string;
  fallback: boolean;
  created_at: string;
}

export interface AvatarCapabilityItem {
  id: string;
  label: string;
  cue: string;
  default_motion?: string | null;
}

export interface AvatarCapabilitiesPayload {
  pack_id: string;
  pack_name: string;
  persona_style?: string;
  disabled_motions?: string[];
  expressions: AvatarCapabilityItem[];
  motions: AvatarCapabilityItem[];
  loops: string[];
  fx_params: AvatarCapabilityItem[];
  outer_particles: string[];
}

export interface AvatarCuePayload {
  expression: string | null;
  motion: string | null;
  loop: string | null;
  fx: Record<string, number>;
  outer_particle: "none" | "zzz" | "music" | "sparkle" | "heart";
  hold_ms: number;
  confidence: number;
  source: "systemone" | "chat_json" | "heuristic" | "fallback";
  latency_ms: number;
}

export const decisionApi = {
  getConfig: () => request<DecisionConfigResponse>("/api/v1/decision/config"),

  updateConfig: (payload: DecisionConfigUpdate) =>
    request<DecisionConfigResponse>("/api/v1/decision/config", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  getRecentTraces: () => request<DecisionTraceItem[]>("/api/v1/decision/recent"),

  getAvatarCapabilities: () =>
    request<AvatarCapabilitiesPayload>("/api/v1/decision/avatar-capabilities"),

  syncAvatarCapabilities: (payload: AvatarCapabilitiesPayload) =>
    request<AvatarCapabilitiesPayload>("/api/v1/decision/avatar-capabilities", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
};
