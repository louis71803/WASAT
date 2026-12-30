import { request } from "./client";

export type WebSearchProvider = "rss_only" | "tavily" | "brave" | "searxng";
export type InterestSeedSource = "auto_inferred" | "user_explicit";

export interface WebRadarConfigResponse {
  enabled: boolean;
  provider: WebSearchProvider;
  api_key_masked: string;
  has_api_key: boolean;
  searxng_url: string;
  custom_rss_urls: string[];
  firewall_blocked_count: number;
  proactive_share_enabled: boolean;
  weekly_share_cap: number;
}

export interface WebRadarConfigUpdate {
  enabled?: boolean;
  provider?: WebSearchProvider;
  api_key?: string;
  searxng_url?: string;
  custom_rss_urls?: string[];
  proactive_share_enabled?: boolean;
  weekly_share_cap?: number;
}

export interface WebRadarTestRequest {
  provider?: WebSearchProvider;
  api_key?: string;
  searxng_url?: string;
  custom_rss_urls?: string[];
  query?: string;
}

export interface WebRadarTestResponse {
  ok: boolean;
  provider: WebSearchProvider;
  result_count: number;
  latency_ms: number;
  sample_title: string;
  message: string;
}

export interface InterestSeedItem {
  id: number;
  topic: string;
  affinity_score: number;
  mention_count: number;
  source_hint: string;
  ready_after: string;
  cooldown_until: string | null;
  source: InterestSeedSource;
  muted: boolean;
  created_at: string;
  updated_at: string;
}

export interface SharedTopicItem {
  id: number;
  url: string;
  title: string;
  topic: string;
  persona_id: number | null;
  notification_id: number | null;
  message_id: number | null;
  feedback_score: number;
  feedback_settled: boolean;
  shared_at: string;
}

export interface InterestSeedsOverviewResponse {
  seeds: InterestSeedItem[];
  recent_shares: SharedTopicItem[];
  shares_last_7_days: number;
  weekly_share_cap: number;
}

export interface InterestSeedUpdatePayload {
  muted?: boolean;
  affinity_score?: number;
  clear_cooldown?: boolean;
}

export const webRadarApi = {
  getConfig: () => request<WebRadarConfigResponse>("/api/v1/web-radar/config"),

  updateConfig: (payload: WebRadarConfigUpdate) =>
    request<WebRadarConfigResponse>("/api/v1/web-radar/config", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  testSearch: (payload?: WebRadarTestRequest) =>
    request<WebRadarTestResponse>("/api/v1/web-radar/test", {
      method: "POST",
      body: JSON.stringify(payload ?? {}),
    }),

  listInterestSeeds: () => request<InterestSeedsOverviewResponse>("/api/v1/web-radar/interests"),

  createInterestSeed: (topic: string, sourceHint = "") =>
    request<InterestSeedItem>("/api/v1/web-radar/interests", {
      method: "POST",
      body: JSON.stringify({ topic, source_hint: sourceHint }),
    }),

  updateInterestSeed: (seedId: number, payload: InterestSeedUpdatePayload) =>
    request<InterestSeedItem>(`/api/v1/web-radar/interests/${seedId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteInterestSeed: (seedId: number) =>
    request<void>(`/api/v1/web-radar/interests/${seedId}`, {
      method: "DELETE",
    }),
};
