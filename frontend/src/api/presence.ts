import { request } from "./client";

export type PresenceSource = "host_agent" | "browser";
export type PresenceState = "active" | "idle" | "away";
export type BreakType = "micro" | "long";
export type BreakAction = "done" | "snooze" | "skip";

export interface BreakConfig {
  break_engine_enabled: boolean;
  presence_host_enabled: boolean;
  break_micro_interval_min: number;
  break_micro_duration_sec: number;
  break_long_interval_min: number;
  break_long_duration_sec: number;
  break_idle_pause_sec: number;
  break_idle_reset_sec: number;
  break_snooze_min: number;
  break_pause_during_fullscreen: boolean;
  break_pause_during_pomodoro: boolean;
  break_pause_during_away_schedule: boolean;
  break_notify_discord: boolean;
}

export type BreakConfigUpdate = Partial<BreakConfig>;

export interface ActiveBreakResponse {
  break_id: string;
  notification_id?: number | null;
  break_type: BreakType;
  title: string;
  suggestion: string;
  duration_sec: number;
  remaining_sec: number;
  progress_pct: number;
  avatar_action: "drink_water" | "look_far" | "stretch" | "breathe";
  started_at: string;
}

export interface PresenceStatusResponse {
  presence_state: PresenceState;
  source: PresenceSource | null;
  host_connected: boolean;
  device_id: string | null;
  os_type: string | null;
  idle_sec: number;
  is_fullscreen: boolean;
  last_heartbeat_at: string | null;
  continuous_active_sec: number;
  next_micro_in_sec: number | null;
  next_long_in_sec: number | null;
  active_break: ActiveBreakResponse | null;
  paused_reason: string | null;
  config: BreakConfig;
}

export interface PresenceHeartbeatPayload {
  device_id?: string;
  os_type?: string;
  idle_sec: number;
  is_fullscreen?: boolean;
  source: PresenceSource;
}

export const presenceApi = {
  getStatus: () => request<PresenceStatusResponse>("/api/v1/presence/status"),

  updateConfig: (patch: BreakConfigUpdate) =>
    request<BreakConfig>("/api/v1/presence/config", {
      method: "PUT",
      body: JSON.stringify(patch),
    }),

  sendHeartbeat: (payload: PresenceHeartbeatPayload) =>
    request<{ ok: boolean; source: PresenceSource; idle_sec: number }>(
      "/api/v1/presence/heartbeat",
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    ),

  sendBreakAction: (action: BreakAction, channel: "web" | "cubic" = "web") =>
    request<{ ok: boolean; outcome: string | null }>("/api/v1/presence/break/action", {
      method: "POST",
      body: JSON.stringify({ action, channel }),
    }),

  triggerBreak: (breakType: BreakType) =>
    request<ActiveBreakResponse>("/api/v1/presence/break/trigger", {
      method: "POST",
      body: JSON.stringify({ break_type: breakType }),
    }),
};
