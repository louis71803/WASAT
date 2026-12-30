import { request } from "./client";
import type { AttachmentSummary } from "./attachments";
import type { AvatarCuePayload } from "./decision";
import type { TransactionDraftResponse } from "./finance";
import type { MessageSticker } from "./stickers";
import {
  streamAgentChat,
  streamChat,
  type StreamChatCallbacks,
  type StreamChatDonePayload,
  type StreamChatPayload,
  type ToolReceipt,
} from "./agentStream";

export {
  streamAgentChat,
  streamChat,
  type StreamChatCallbacks,
  type StreamChatDonePayload,
  type StreamChatPayload,
  type ToolReceipt,
};

export interface ToolExecutionCard {
  id?: string;
  tool_name: string;
  arguments: Record<string, unknown>;
  result: unknown;
}

export interface ChatResponse {
  conversation_id: number;
  reply: string;
  bubbles?: string[];
  steps_used: number;
  tool_cards: ToolExecutionCard[];
  tool_receipts?: ToolReceipt[];
  transaction_drafts: TransactionDraftResponse[];
  attachments?: AttachmentSummary[];
  avatar_cue?: AvatarCuePayload | null;
  sticker?: MessageSticker | null;
  persona_id?: number | null;
}

export interface MessageItem {
  id: number;
  conversation_id: number;
  role: "user" | "assistant" | "tool";
  content: string;
  tool_calls_json?: string | null;
  created_at: string;
  attachments?: AttachmentSummary[];
  tool_receipts?: ToolReceipt[];
  sticker?: MessageSticker | null;
  bubbles?: string[];
}

export interface ConversationSummary {
  id: number;
  title: string;
  channel: string;
  persona_id?: number | null;
  persona_name?: string | null;
  is_archived: boolean;
  is_pinned?: boolean;
  created_at: string;
  updated_at: string;
}

export interface ConversationPatchRequest {
  title?: string;
  is_archived?: boolean;
  is_pinned?: boolean;
}

export interface ConversationDetailResponse extends ConversationSummary {
  messages: MessageItem[];
}

export interface PersonaResponse {
  id: number;
  name: string;
  content_md: string;
  is_active: boolean;
  avatar_pack_id?: string | null;
  updated_at: string;
}

export interface PersonaCreatePayload {
  name: string;
  content_md: string;
  is_active?: boolean;
  avatar_pack_id?: string | null;
}

export interface PersonaUpdatePayload {
  name?: string;
  content_md?: string;
  is_active?: boolean;
  avatar_pack_id?: string | null;
}

export interface OfficialTwinsImportResponse {
  created: PersonaResponse[];
  skipped: string[];
  personas: PersonaResponse[];
}

export interface ProfileFactResponse {
  id: number;
  category: string;
  fact_key: string;
  fact_value: string;
  previous_value?: string | null;
  source_message_id?: number | null;
  updated_at: string;
}

export interface MemorySearchHit {
  message_id: number;
  conversation_id: number;
  role: string;
  content: string;
  created_at: string;
  source_type?: "message" | "diary";
  match_type?: "keyword" | "semantic" | "hybrid";
  similarity?: number | null;
  persona_name?: string | null;
}

export interface SseEventMap {
  meta?: { conversation_id: number };
  text_delta?: { delta: string };
  tool_call?: { id: string; tool_name: string; arguments: Record<string, unknown> };
  tool_result?: { id: string; tool_name: string; result: unknown };
  transaction_draft?: TransactionDraftResponse;
  assistant_attachments?: { attachments: AttachmentSummary[] };
  tool_receipts?: { receipts: ToolReceipt[] };
  avatar_cue?: AvatarCuePayload;
  assistant_sticker?: { sticker: MessageSticker };
  done?: StreamChatDonePayload;
}

const personaQuery = (personaId?: number | null): string =>
  typeof personaId === "number" ? `?persona_id=${personaId}` : "";

export const agentApi = {
  getDailyConversation: (personaId?: number | null) =>
    request<ConversationSummary | null>(
      `/api/v1/agent/conversations/daily${personaQuery(personaId)}`
    ),

  rotateDailyConversation: (personaId?: number | null) =>
    request<ConversationSummary>(
      `/api/v1/agent/conversations/daily/rotate${personaQuery(personaId)}`,
      { method: "POST" }
    ),

  getConversations: (includeArchived = false) =>
    request<ConversationSummary[]>(
      `/api/v1/agent/conversations?include_archived=${includeArchived}`
    ),

  getConversationDetail: (id: number) =>
    request<ConversationDetailResponse>(`/api/v1/agent/conversations/${id}`),

  updateConversation: (id: number, data: ConversationPatchRequest) =>
    request<ConversationSummary>(`/api/v1/agent/conversations/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),

  deleteConversation: (id: number) =>
    request<void>(`/api/v1/agent/conversations/${id}`, {
      method: "DELETE",
    }),

  getPersonas: () =>
    request<PersonaResponse[]>("/api/v1/agent/personas"),

  createPersona: (data: PersonaCreatePayload) =>
    request<PersonaResponse>("/api/v1/agent/personas", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  updatePersona: (id: number, data: PersonaUpdatePayload) =>
    request<PersonaResponse>(`/api/v1/agent/personas/${id}`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),

  deletePersona: (id: number) =>
    request<void>(`/api/v1/agent/personas/${id}`, {
      method: "DELETE",
    }),

  importOfficialTwins: () =>
    request<OfficialTwinsImportResponse>("/api/v1/agent/personas/presets/official-twins", {
      method: "POST",
    }),

  getMemoryProfile: () =>
    request<ProfileFactResponse[]>("/api/v1/agent/memory/profile"),

  upsertMemoryProfileFact: (data: { category: string; fact_key: string; fact_value: string }) =>
    request<ProfileFactResponse>("/api/v1/agent/memory/profile", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  updateProfileFact: (factId: number, data: { fact_value: string; category?: string }) =>
    request<ProfileFactResponse>(`/api/v1/agent/memory/profile/${factId}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),

  deleteProfileFact: (factId: number) =>
    request<void>(`/api/v1/agent/memory/profile/${factId}`, {
      method: "DELETE",
    }),

  searchMemory: (q: string) =>
    request<MemorySearchHit[]>(`/api/v1/agent/memory/search?q=${encodeURIComponent(q)}`),

  streamChat: streamAgentChat,
};
