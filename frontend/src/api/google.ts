import { request } from "./client";

export interface GoogleConfigUpdate {
  enabled?: boolean;
  bidirectional_enabled?: boolean;
  pull_interval_minutes?: number;
  client_id?: string;
  client_secret?: string;
  sync_calendar?: boolean;
  sync_tasks?: boolean;
  calendar_id?: string;
  tasklist_id?: string;
}

export interface GoogleStatusResponse {
  configured: boolean;
  connected: boolean;
  enabled: boolean;
  bidirectional_enabled: boolean;
  pull_interval_minutes: number;
  account_email: string;
  sync_calendar: boolean;
  sync_tasks: boolean;
  calendar_id: string;
  tasklist_id: string;
  linked_count: number;
  last_synced_at: string | null;
  last_pulled_at: string | null;
  last_error: string | null;
  client_id_masked: string;
  client_secret_masked: string;
}

export interface GoogleAuthorizeUrlResponse {
  authorize_url: string;
  state: string;
}

export interface GoogleSyncNowResponse {
  synced_events: number;
  synced_tasks: number;
  pulled_events: number;
  pulled_tasks: number;
  errors: string[];
}

export const googleApi = {
  getStatus: () => request<GoogleStatusResponse>("/api/v1/integrations/google/status"),

  updateConfig: (data: GoogleConfigUpdate) =>
    request<GoogleStatusResponse>("/api/v1/integrations/google/config", {
      method: "PUT",
      body: JSON.stringify(data),
    }),

  getAuthorizeUrl: (redirectUri: string) =>
    request<GoogleAuthorizeUrlResponse>(
      `/api/v1/integrations/google/auth-url?redirect_uri=${encodeURIComponent(redirectUri)}`
    ),

  disconnect: () =>
    request<GoogleStatusResponse>("/api/v1/integrations/google/disconnect", {
      method: "POST",
    }),

  syncNow: (direction: "both" | "push" | "pull" = "both") =>
    request<GoogleSyncNowResponse>(`/api/v1/integrations/google/sync-now?direction=${direction}`, {
      method: "POST",
    }),
};
