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
  feature_habits_enabled: boolean;
  feature_proactive_enabled: boolean;
  feature_reviews_enabled: boolean;
  feature_diary_enabled?: boolean;
  chat_bubble_split_enabled?: boolean;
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
  feature_habits_enabled?: boolean;
  feature_proactive_enabled?: boolean;
  feature_reviews_enabled?: boolean;
  feature_diary_enabled?: boolean;
  chat_bubble_split_enabled?: boolean;
}

export interface LLMInlineProbeRequest {
  provider_id?: number;
  provider_mode?: "openai_compatible" | "litellm";
  base_url?: string;
  api_key?: string;
  model?: string;
}

export interface ConnectionTestResponse {
  ok: boolean;
  provider: string;
  message: string;
}

export interface LLMProviderResponse {
  id: number;
  name: string;
  provider_mode: "openai_compatible" | "litellm";
  base_url: string;
  api_key_masked: string;
  default_model: string;
  cached_models: string[];
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface LLMProviderCreate {
  name: string;
  provider_mode?: "openai_compatible" | "litellm";
  base_url: string;
  api_key?: string;
  default_model: string;
  cached_models?: string[];
  is_active?: boolean;
}

export interface LLMProviderUpdate {
  name?: string;
  provider_mode?: "openai_compatible" | "litellm";
  base_url?: string;
  api_key?: string;
  default_model?: string;
  cached_models?: string[];
  is_active?: boolean;
}

export interface FetchModelsResponse {
  ok: boolean;
  models: string[];
  message: string;
}

export interface ImportLiteLLMYamlRequest {
  name: string;
  base_url: string;
  api_key?: string;
  yaml_content: string;
  activate?: boolean;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  env: string;
  environment: string;
  firefly_target: string;
  firefly_configured: boolean;
  connected_terminals: number;
}

export const settingsApi = {
  getHealth: () => request<HealthResponse>("/api/v1/health"),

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

  testLLM: (probe?: LLMInlineProbeRequest) =>
    request<ConnectionTestResponse>("/api/v1/settings/test-llm", {
      method: "POST",
      body: probe ? JSON.stringify(probe) : undefined,
    }),

  listProviders: () =>
    request<LLMProviderResponse[]>("/api/v1/settings/providers"),

  createProvider: (data: LLMProviderCreate) =>
    request<LLMProviderResponse>("/api/v1/settings/providers", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  updateProvider: (id: number, data: LLMProviderUpdate) =>
    request<LLMProviderResponse>(`/api/v1/settings/providers/${id}`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),

  deleteProvider: (id: number) =>
    request<void>(`/api/v1/settings/providers/${id}`, {
      method: "DELETE",
    }),

  activateProvider: (id: number) =>
    request<LLMProviderResponse>(`/api/v1/settings/providers/${id}/activate`, {
      method: "POST",
    }),

  fetchModels: (data: { provider_id?: number; base_url: string; api_key?: string }) =>
    request<FetchModelsResponse>("/api/v1/settings/providers/fetch-models", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  importLiteLLMYaml: (data: ImportLiteLLMYamlRequest) =>
    request<LLMProviderResponse>("/api/v1/settings/providers/import-litellm-yaml", {
      method: "POST",
      body: JSON.stringify(data),
    }),
};
