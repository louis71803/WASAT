import { request } from "./client";

export interface DiscordConfigMasked {
  enabled: boolean;
  bot_token: string;
  has_bot_token: boolean;
  allowed_user_id: string;
  notify_channel_id: string;
  chat_channel_id: string;
  debounce_ms: number;
  react_only_enabled: boolean;
}

export interface DiscordConfigUpdate {
  enabled?: boolean;
  bot_token?: string;
  allowed_user_id?: string;
  notify_channel_id?: string;
  chat_channel_id?: string;
  debounce_ms?: number;
  react_only_enabled?: boolean;
}

export interface DiscordStatusResponse {
  installed: boolean;
  enabled: boolean;
  running: boolean;
  bot_user: string | null;
  guild_count: number;
  last_error: string | null;
  config: DiscordConfigMasked;
}

export interface TestNotifyResponse {
  ok: boolean;
  message: string;
  target: string;
}

export const discordApi = {
  getStatus: () => request<DiscordStatusResponse>("/api/v1/channels/discord/status"),

  updateConfig: (data: DiscordConfigUpdate) =>
    request<DiscordStatusResponse>("/api/v1/channels/discord/config", {
      method: "PUT",
      body: JSON.stringify(data),
    }),

  startBot: () =>
    request<DiscordStatusResponse>("/api/v1/channels/discord/start", {
      method: "POST",
    }),

  stopBot: () =>
    request<DiscordStatusResponse>("/api/v1/channels/discord/stop", {
      method: "POST",
    }),

  testNotify: () =>
    request<TestNotifyResponse>("/api/v1/channels/discord/test-notify", {
      method: "POST",
    }),
};
