import { request } from "./client";

export type WebSearchProvider = "rss_only" | "tavily" | "brave" | "searxng";

export interface WebRadarConfigResponse {
  enabled: boolean;
  provider: WebSearchProvider;
  api_key_masked: string;
  has_api_key: boolean;
  searxng_url: string;
  custom_rss_urls: string[];
  firewall_blocked_count: number;
}

export interface WebRadarConfigUpdate {
  enabled?: boolean;
  provider?: WebSearchProvider;
  api_key?: string;
  searxng_url?: string;
  custom_rss_urls?: string[];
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
};
