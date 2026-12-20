import { request } from "./client";

export type ModelRoleName = "chat" | "worker" | "embedding" | "vision" | "decision";

export interface RoleAssignmentState {
  role: ModelRoleName;
  provider_id: number | null;
  model: string;
  effective_provider_id: number | null;
  effective_provider_name: string;
  effective_model: string;
  inherits_chat: boolean;
  configured: boolean;
}

export type ModelRolesResponse = Record<ModelRoleName, RoleAssignmentState>;

export interface RoleAssignmentInput {
  provider_id: number | null;
  model: string;
}

export type ModelRolesUpdateRequest = Partial<Record<ModelRoleName, RoleAssignmentInput>>;

export interface RoleTestRequest {
  provider_id?: number | null;
  model?: string | null;
}

export interface RoleConnectionTestResponse {
  ok: boolean;
  role: ModelRoleName;
  provider_name: string;
  model: string;
  latency_ms: number;
  dimensions: number | null;
  message: string;
}

export const modelRolesApi = {
  getRoles: () => request<ModelRolesResponse>("/api/v1/settings/model-roles"),

  updateRoles: (payload: ModelRolesUpdateRequest) =>
    request<ModelRolesResponse>("/api/v1/settings/model-roles", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  testRole: (role: ModelRoleName, override?: RoleTestRequest) =>
    request<RoleConnectionTestResponse>(`/api/v1/settings/model-roles/${role}/test`, {
      method: "POST",
      body: override ? JSON.stringify(override) : undefined,
    }),
};
