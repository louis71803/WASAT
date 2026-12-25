import { extractResponseErrorDetail } from "./client";
import type { AttachmentSummary } from "./attachments";
import type { AvatarCuePayload } from "./decision";
import type { TransactionDraftResponse } from "./finance";

export interface StreamChatPayload {
  message: string;
  conversation_id?: number;
  channel?: string;
  attachment_ids?: number[];
}

export interface StreamChatDonePayload {
  conversation_id: number;
  message_id?: number | null;
  steps_used: number;
  bubbles?: string[];
  attachments?: AttachmentSummary[];
  avatar_cue?: AvatarCuePayload | null;
  persona_id?: number | null;
}

export interface StreamChatCallbacks {
  onMeta?: (data: { conversation_id: number }) => void;
  onDelta?: (delta: string) => void;
  onToolCall?: (data: { id: string; tool_name: string; arguments: Record<string, unknown> }) => void;
  onToolResult?: (data: { id: string; tool_name: string; result: unknown }) => void;
  onDraft?: (draft: TransactionDraftResponse) => void;
  onAssistantAttachments?: (attachments: AttachmentSummary[]) => void;
  onAvatarCue?: (cue: AvatarCuePayload) => void;
  onDone?: (data: StreamChatDonePayload) => void;
  onError?: (err: Error) => void;
}

export async function streamAgentChat(
  payload: StreamChatPayload,
  callbacks: StreamChatCallbacks
): Promise<void> {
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
          const parsed = JSON.parse(dataStr) as Record<string, unknown>;
          if (eventType === "meta") {
            callbacks.onMeta?.(parsed as { conversation_id: number });
          } else if (eventType === "text_delta") {
            callbacks.onDelta?.(typeof parsed.delta === "string" ? parsed.delta : "");
          } else if (eventType === "tool_call") {
            callbacks.onToolCall?.(
              parsed as { id: string; tool_name: string; arguments: Record<string, unknown> }
            );
          } else if (eventType === "tool_result") {
            callbacks.onToolResult?.(
              parsed as { id: string; tool_name: string; result: unknown }
            );
          } else if (eventType === "transaction_draft") {
            callbacks.onDraft?.(parsed as unknown as TransactionDraftResponse);
          } else if (eventType === "assistant_attachments") {
            if (Array.isArray(parsed.attachments) && parsed.attachments.length > 0) {
              attachmentsDelivered = true;
              callbacks.onAssistantAttachments?.(parsed.attachments as AttachmentSummary[]);
            }
          } else if (eventType === "avatar_cue") {
            avatarCueDelivered = true;
            callbacks.onAvatarCue?.(parsed as unknown as AvatarCuePayload);
          } else if (eventType === "done") {
            const doneData = parsed as unknown as StreamChatDonePayload;
            if (!attachmentsDelivered && Array.isArray(doneData.attachments) && doneData.attachments.length > 0) {
              attachmentsDelivered = true;
              callbacks.onAssistantAttachments?.(doneData.attachments);
            }
            if (!avatarCueDelivered && doneData.avatar_cue) {
              avatarCueDelivered = true;
              callbacks.onAvatarCue?.(doneData.avatar_cue);
            }
            callbacks.onDone?.(doneData);
          }
        } catch (e) {
          console.error("Failed to parse SSE JSON:", e, dataStr);
        }
      }
    }
  } catch (err) {
    callbacks.onError?.(err instanceof Error ? err : new Error(String(err)));
  }
}

export const streamChat = streamAgentChat;
