import { request } from "./client";

export type OpenLoopCategory = "work_study" | "health" | "relationship" | "decision" | "life";
export type OpenLoopStatus = "open" | "followed_up" | "resolved" | "expired";
export type LoreTimeSlot = "" | "morning" | "afternoon" | "evening" | "late_night";

export interface OpenLoopItem {
  id: number;
  title: string;
  context_note: string;
  category: OpenLoopCategory;
  status: OpenLoopStatus;
  follow_up_after: string;
  expires_at: string;
  origin_persona_id: number | null;
  origin_persona_name: string | null;
  follow_up_count: number;
  last_followed_up_at: string | null;
  resolution_note: string;
  created_at: string;
  updated_at: string;
}

export interface OpenLoopCreatePayload {
  title: string;
  context_note?: string;
  category?: OpenLoopCategory;
  follow_up_after_hours?: number;
  expires_in_days?: number;
}

export interface MoodResidueState {
  persona_id: number;
  mood_tag: string;
  mood_summary: string;
  intensity: number;
  source: string;
  expires_at: string;
  updated_at: string;
  throttled?: boolean;
}

export interface ActivePersonaMoodResponse {
  persona_id: number;
  persona_name: string;
  mood_residue: MoodResidueState | null;
  time_slot: Exclude<LoreTimeSlot, "">;
  life_slice: string;
}

export interface MoodPingPayload {
  intensity: 1 | 2 | 3;
  expression?: string | null;
}

export interface LoreEntryItem {
  id: number;
  persona_id: number | null;
  title: string;
  triggers: string[];
  time_slot: LoreTimeSlot;
  content: string;
  priority: number;
  enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface LoreCreatePayload {
  persona_id?: number | null;
  title: string;
  triggers: string[];
  time_slot?: LoreTimeSlot;
  content: string;
  priority?: number;
  enabled?: boolean;
}

export interface LoreUpdatePayload {
  persona_id?: number | null;
  title?: string;
  triggers?: string[];
  time_slot?: LoreTimeSlot;
  content?: string;
  priority?: number;
  enabled?: boolean;
}

export const listOpenLoops = (status: "active" | "all" = "active") =>
  request<OpenLoopItem[]>(`/api/v1/agent/open-loops?status=${encodeURIComponent(status)}`);

export const createOpenLoop = (payload: OpenLoopCreatePayload) =>
  request<OpenLoopItem>("/api/v1/agent/open-loops", { method: "POST", body: JSON.stringify(payload) });

export const resolveOpenLoop = (loopId: number, resolutionNote = "") =>
  request<OpenLoopItem>(`/api/v1/agent/open-loops/${loopId}/resolve`, {
    method: "POST",
    body: JSON.stringify({ resolution_note: resolutionNote }),
  });

export const deleteOpenLoop = (loopId: number) =>
  request<void>(`/api/v1/agent/open-loops/${loopId}`, { method: "DELETE" });

export const getActivePersonaMood = () =>
  request<ActivePersonaMoodResponse>("/api/v1/agent/personas/active/mood");

export const sendAvatarMoodPing = (payload: MoodPingPayload) =>
  request<MoodResidueState>("/api/v1/agent/personas/active/mood-ping", {
    method: "POST",
    body: JSON.stringify(payload),
  });

let lastPingIntensity: number | null = null;
let lastPingAt = 0;

export function sendAvatarMoodPingDebounced(intensity: 1 | 2 | 3, expression?: string | null): void {
  const now = Date.now();
  if (lastPingIntensity === intensity && now - lastPingAt < 2500) return;
  lastPingIntensity = intensity;
  lastPingAt = now;
  void sendAvatarMoodPing({ intensity, expression: expression ?? undefined }).catch(() => {});
}

export const listLoreEntries = (personaId?: number | null) =>
  request<LoreEntryItem[]>(`/api/v1/agent/lore${typeof personaId === "number" ? `?persona_id=${personaId}` : ""}`);

export const createLoreEntry = (payload: LoreCreatePayload) =>
  request<LoreEntryItem>("/api/v1/agent/lore", { method: "POST", body: JSON.stringify(payload) });

export const updateLoreEntry = (id: number, payload: LoreUpdatePayload) =>
  request<LoreEntryItem>(`/api/v1/agent/lore/${id}`, { method: "PATCH", body: JSON.stringify(payload) });

export const deleteLoreEntry = (id: number) =>
  request<void>(`/api/v1/agent/lore/${id}`, { method: "DELETE" });

export const seedOfficialTwinsLore = () =>
  request<{ seeded: number }>("/api/v1/agent/lore/seed-twins", { method: "POST" });
