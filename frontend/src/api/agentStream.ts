import { extractResponseErrorDetail } from "./client";
import type { AttachmentSummary } from "./attachments";
import type { AvatarCuePayload } from "./decision";
import type { TransactionDraftResponse } from "./finance";
import type { MessageSticker } from "./stickers";

export interface ToolReceipt {
  tool: string;
  status: "ok" | "error";
  label: string;
  detail: string;
}

export interface StreamChatPayload {
  message: string;
  conversation_id?: number;
  channel?: string;
  attachment_ids?: number[];
  reply_to_message_id?: number;
  reply_to_snippet?: string;
}

export interface StreamChatDonePayload {
  conversation_id: number;
  message_id?: number | null;
  steps_used: number;
  bubbles?: string[];
  attachments?: AttachmentSummary[];
  tool_receipts?: ToolReceipt[];
  avatar_cue?: AvatarCuePayload | null;
  sticker?: MessageSticker | null;
  persona_id?: number | null;
}

export interface StreamChatCallbacks {
  onMeta?: (data: { conversation_id: number }) => void;
  onDelta?: (delta: string) => void;
  onToolCall?: (data: { id: string; tool_name: string; arguments: Record<string, unknown> }) => void;
  onToolResult?: (data: { id: string; tool_name: string; result: unknown }) => void;
  onDraft?: (draft: TransactionDraftResponse) => void;
  onAssistantAttachments?: (attachments: AttachmentSummary[]) => void;
  onToolReceipts?: (receipts: ToolReceipt[]) => void;
  onAvatarCue?: (cue: AvatarCuePayload) => void;
  onAssistantSticker?: (sticker: MessageSticker) => void;
  onDone?: (data: StreamChatDonePayload) => void;
  onError?: (err: Error) => void;
}

export interface StreamChatOptions {
  signal?: AbortSignal;
  inactivityTimeoutMs?: number;
}

const DEFAULT_INACTIVITY_TIMEOUT_MS = 120_000;

function readChunkWithTimeout(
  reader: ReadableStreamDefaultReader<Uint8Array>,
  timeoutMs: number
): Promise<ReadableStreamReadResult<Uint8Array>> {
  return new Promise((resolve, reject) => {
    const timer = window.setTimeout(() => {
      void reader.cancel().catch(() => undefined);
      reject(new Error("模型回應逾時，請稍後再試或檢查供應商連線狀態。"));
    }, timeoutMs);
    reader.read().then(
      (res) => {
        window.clearTimeout(timer);
        resolve(res);
      },
      (err: unknown) => {
        window.clearTimeout(timer);
        reject(err);
      }
    );
  });
}

export async function streamAgentChat(
  payload: StreamChatPayload,
  callbacks: StreamChatCallbacks,
  options?: StreamChatOptions
): Promise<void> {
  const timeoutMs = options?.inactivityTimeoutMs ?? DEFAULT_INACTIVITY_TIMEOUT_MS;
  const externalSignal = options?.signal;
  let settled = false;
  let lastConvId: number | null = payload.conversation_id ?? null;

  const dispatchFrame = (
    part: string,
    flags: {
      avatarCueDelivered: boolean;
      attachmentsDelivered: boolean;
      receiptsDelivered: boolean;
      stickerDelivered: boolean;
    }
  ) => {
    const lines = part.split("\n").map((l) => l.trim()).filter(Boolean);
    let eventType = "";
    let dataStr = "";

    for (const line of lines) {
      if (line.startsWith("event:")) {
        eventType = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        dataStr = line.slice(5).trim();
      }
    }
    if (!eventType || !dataStr) return;

    try {
      const parsed = JSON.parse(dataStr) as Record<string, unknown>;
      if (eventType === "meta") {
        const meta = parsed as { conversation_id: number };
        if (typeof meta.conversation_id === "number") lastConvId = meta.conversation_id;
        callbacks.onMeta?.(meta);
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
          flags.attachmentsDelivered = true;
          callbacks.onAssistantAttachments?.(parsed.attachments as AttachmentSummary[]);
        }
      } else if (eventType === "tool_receipts") {
        if (Array.isArray(parsed.receipts) && parsed.receipts.length > 0) {
          flags.receiptsDelivered = true;
          callbacks.onToolReceipts?.(parsed.receipts as ToolReceipt[]);
        }
      } else if (eventType === "avatar_cue") {
        flags.avatarCueDelivered = true;
        callbacks.onAvatarCue?.(parsed as unknown as AvatarCuePayload);
      } else if (eventType === "assistant_sticker") {
        const rawSticker = parsed.sticker;
        if (rawSticker && typeof rawSticker === "object") {
          flags.stickerDelivered = true;
          callbacks.onAssistantSticker?.(rawSticker as MessageSticker);
        }
      } else if (eventType === "done") {
        const doneData = parsed as unknown as StreamChatDonePayload;
        if (!flags.attachmentsDelivered && Array.isArray(doneData.attachments) && doneData.attachments.length > 0) {
          flags.attachmentsDelivered = true;
          callbacks.onAssistantAttachments?.(doneData.attachments);
        }
        if (!flags.receiptsDelivered && Array.isArray(doneData.tool_receipts) && doneData.tool_receipts.length > 0) {
          flags.receiptsDelivered = true;
          callbacks.onToolReceipts?.(doneData.tool_receipts);
        }
        if (!flags.avatarCueDelivered && doneData.avatar_cue) {
          flags.avatarCueDelivered = true;
          callbacks.onAvatarCue?.(doneData.avatar_cue);
        }
        if (!flags.stickerDelivered && doneData.sticker) {
          flags.stickerDelivered = true;
          callbacks.onAssistantSticker?.(doneData.sticker);
        }
        settled = true;
        callbacks.onDone?.(doneData);
      }
    } catch (e) {
      console.error("Failed to parse SSE JSON:", e, dataStr);
    }
  };

  try {
    const flags = {
      avatarCueDelivered: false,
      attachmentsDelivered: false,
      receiptsDelivered: false,
      stickerDelivered: false,
    };
    const res = await fetch("/api/v1/agent/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...payload, stream: true }),
      signal: externalSignal,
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
      if (externalSignal?.aborted) {
        await reader.cancel().catch(() => undefined);
        return;
      }
      const { value, done } = await readChunkWithTimeout(reader, timeoutMs);
      if (done) {
        buffer += decoder.decode();
        break;
      }
      buffer += decoder.decode(value, { stream: true });

      const parts = buffer.split("\n\n");
      buffer = parts.pop() || "";
      for (const part of parts) {
        dispatchFrame(part, flags);
      }
    }

    if (buffer.trim()) {
      for (const part of buffer.split("\n\n")) {
        dispatchFrame(part, flags);
      }
    }

    if (!settled && !externalSignal?.aborted) {
      settled = true;
      if (lastConvId !== null) {
        callbacks.onDone?.({ conversation_id: lastConvId, steps_used: 1 });
      } else {
        callbacks.onError?.(new Error("串流連線提前中斷，請再試一次。"));
      }
    }
  } catch (err) {
    if (externalSignal?.aborted) return;
    if (!settled) {
      settled = true;
      callbacks.onError?.(err instanceof Error ? err : new Error(String(err)));
    }
  }
}

export const streamChat = streamAgentChat;
