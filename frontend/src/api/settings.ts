import { request } from "./client";

export interface AppSettingsResponse {
  user_name: string;
  bot_name: string;
  timezone: string;
  currency: string;
  llm_provider_mode: "openai_compatible" | "litellm";
  llm_base_url: string;
  llm_api_key: string;
  llm_model: string;
  firefly_base_url: string;
  firefly_api_token: string;
}

export interface AppSettingsUpdate {
  user_name?: string;
  bot_name?: string;
  timezone?: string;
  currency?: string;
  llm_provider_mode?: "openai_compatible" | "litellm";
  llm_base_url?: string;
  llm_api_key?: string;
  llm_model?: string;
  firefly_base_url?: string;
  firefly_api_token?: string;
}

export interface ConnectionTestResponse {
  ok: boolean;
  provider: string;
  message: string;
}

export const settingsApi = {
  getSettings: () => request<AppSettingsResponse>("/api/v1/settings"),

  updateSettings: (data: AppSettingsUpdate) =>
    request<AppSettingsResponse>("/api/v1/settings", {
      method: "PUT",
      body: JSON.stringify(data),
    }),

  testFirefly: () =>
    request<ConnectionTestResponse>("/api/v1/settings/test-firefly", {
      method: "POST",
    }),

  testLLM: () =>
    request<ConnectionTestResponse>("/api/v1/settings/test-llm", {
      method: "POST",
    }),
};
