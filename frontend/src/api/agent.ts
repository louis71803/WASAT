import { extractResponseErrorDetail, request } from "./client";
import type { AttachmentSummary } from "./attachments";
import type { AvatarCuePayload } from "./decision";
import type { TransactionDraftResponse } from "./finance";

export interface ToolExecutionCard {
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
  transaction_drafts: TransactionDraftResponse[];
  attachments?: AttachmentSummary[];
  avatar_cue?: AvatarCuePayload | null;
}

export interface MessageItem {
  id: number;
  conversation_id: number;
  role: "user" | "assistant" | "tool";
  content: string;
  tool_calls_json?: string | null;
  created_at: string;
  attachments?: AttachmentSummary[];
}

export interface ConversationSummary {
  id: number;
  title: string;
  channel: string;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
}

export interface ConversationPatchRequest {
  title?: string;
  is_archived?: boolean;
}

export interface ConversationDetailResponse extends ConversationSummary {
  messages: MessageItem[];
}

export interface PersonaResponse {
  id: number;
  name: string;
  content_md: string;
  is_active: boolean;
  updated_at: string;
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
}

export interface SseEventMap {
  meta?: { conversation_id: number };
  text_delta?: { delta: string };
  tool_call?: { id: string; tool_name: string; arguments: Record<string, unknown> };
  tool_result?: { id: string; tool_name: string; result: unknown };
  transaction_draft?: TransactionDraftResponse;
  assistant_attachments?: { attachments: AttachmentSummary[] };
  avatar_cue?: AvatarCuePayload;
  done?: {
    conversation_id: number;
    steps_used: number;
    bubbles?: string[];
    attachments?: AttachmentSummary[];
    avatar_cue?: AvatarCuePayload | null;
  };
}

export const agentApi = {
  getDailyConversation: () =>
    request<ConversationSummary | null>("/api/v1/agent/conversations/daily"),

  rotateDailyConversation: () =>
    request<ConversationSummary>("/api/v1/agent/conversations/daily/rotate", {
      method: "POST",
    }),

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

  createPersona: (data: { name: string; content_md: string; is_active?: boolean }) =>
    request<PersonaResponse>("/api/v1/agent/personas", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  updatePersona: (id: number, data: { name?: string; content_md?: string; is_active?: boolean }) =>
    request<PersonaResponse>(`/api/v1/agent/personas/${id}`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),

  deletePersona: (id: number) =>
    request<void>(`/api/v1/agent/personas/${id}`, {
      method: "DELETE",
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

  streamChat: async (
    payload: {
      message: string;
      conversation_id?: number;
      channel?: string;
      attachment_ids?: number[];
    },
    callbacks: {
      onMeta?: (data: { conversation_id: number }) => void;
      onDelta?: (delta: string) => void;
      onToolCall?: (data: { id: string; tool_name: string; arguments: Record<string, unknown> }) => void;
      onToolResult?: (data: { id: string; tool_name: string; result: unknown }) => void;
      onDraft?: (draft: TransactionDraftResponse) => void;
      onAssistantAttachments?: (attachments: AttachmentSummary[]) => void;
      onAvatarCue?: (cue: AvatarCuePayload) => void;
      onDone?: (data: {
        conversation_id: number;
        steps_used: number;
        bubbles?: string[];
        attachments?: AttachmentSummary[];
        avatar_cue?: AvatarCuePayload | null;
      }) => void;
      onError?: (err: Error) => void;
    }
  ): Promise<void> => {
    try {
      let avatarCueDelivered = false;
      let attachmentsDelivered = false;
      const res = await fetch("/api/v1/agent/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...payload, stream: true }),
      });

      if (!res.ok) {
        const detail = await extractResponseErrorDetail(res);
        throw new Error(
          detail ? `無法送出：${detail}` : `Chat stream failed: HTTP ${res.status}`
        );
      }

      const reader = res.body?.getReader();
      if (!reader) throw new Error("No response body to stream");

      const decoder = new TextDecoder("utf-8");
      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const parts = buffer.split("\n\n");
        buffer = parts.pop() || "";

        for (const part of parts) {
          const lines = part.split("\n").map((l) => l.trim()).filter(Boolean);
          let eventType = "";
          let dataStr = "";

          for (const line of lines) {
            if (line.startsWith("event:")) {
              eventType = line.replace("event:", "").trim();
            } else if (line.startsWith("data:")) {
              dataStr = line.replace("data:", "").trim();
            }
          }

          if (!eventType || !dataStr) continue;

          try {
            const parsed = JSON.parse(dataStr);
            if (eventType === "meta") callbacks.onMeta?.(parsed);
            else if (eventType === "text_delta") callbacks.onDelta?.(parsed.delta || "");
            else if (eventType === "tool_call") callbacks.onToolCall?.(parsed);
            else if (eventType === "tool_result") callbacks.onToolResult?.(parsed);
            else if (eventType === "transaction_draft") callbacks.onDraft?.(parsed);
            else if (eventType === "assistant_attachments") {
              if (Array.isArray(parsed.attachments) && parsed.attachments.length > 0) {
                attachmentsDelivered = true;
                callbacks.onAssistantAttachments?.(parsed.attachments as AttachmentSummary[]);
              }
            } else if (eventType === "avatar_cue") {
              avatarCueDelivered = true;
              callbacks.onAvatarCue?.(parsed as AvatarCuePayload);
            } else if (eventType === "done") {
              if (!attachmentsDelivered && Array.isArray(parsed.attachments) && parsed.attachments.length > 0) {
                attachmentsDelivered = true;
                callbacks.onAssistantAttachments?.(parsed.attachments as AttachmentSummary[]);
              }
              if (!avatarCueDelivered && parsed.avatar_cue) {
                avatarCueDelivered = true;
                callbacks.onAvatarCue?.(parsed.avatar_cue as AvatarCuePayload);
              }
              callbacks.onDone?.(parsed);
            }
          } catch (e) {
            console.error("Failed to parse SSE JSON:", e, dataStr);
          }
        }
      }
    } catch (err) {
      callbacks.onError?.(err instanceof Error ? err : new Error(String(err)));
    }
  },
};
