import type React from "react";
import { useCallback } from "react";
import {
  agentApi,
  type ConversationDetailResponse,
  type ToolExecutionCard,
  type ToolReceipt,
} from "@/api/agent";
import type { AttachmentSummary } from "@/api/attachments";
import type { MessageSticker } from "@/api/stickers";
import { buildOptimisticReplyMessage, type ReplyTarget } from "@/components/agent/replyQuoteParser";
import { useAvatarStore } from "@/stores/useAvatarStore";

interface UseAgentChatStreamArgs {
  activeConvId: number | null;
  inputMsg: string;
  replyTarget: ReplyTarget | null;
  isStreaming: boolean;
  isUploading: boolean;
  pendingAttachments: AttachmentSummary[];
  abortRef: React.RefObject<AbortController | null>;
  sendingRef: React.RefObject<boolean>;
  streamingConvIdRef: React.RefObject<number | null>;
  setInputMsg: React.Dispatch<React.SetStateAction<string>>;
  setReplyTarget: React.Dispatch<React.SetStateAction<ReplyTarget | null>>;
  setHighlightedMessageId: React.Dispatch<React.SetStateAction<number | null>>;
  clearPending: () => void;
  setOptimisticUserMsg: React.Dispatch<React.SetStateAction<string | null>>;
  setStreamingDelta: React.Dispatch<React.SetStateAction<string>>;
  setStreamingAttachments: React.Dispatch<React.SetStateAction<AttachmentSummary[]>>;
  setStreamingReceipts: React.Dispatch<React.SetStateAction<ToolReceipt[]>>;
  setStreamingSticker: React.Dispatch<React.SetStateAction<MessageSticker | null>>;
  setRevealingMessageId: React.Dispatch<React.SetStateAction<number | null>>;
  setLiveTools: React.Dispatch<React.SetStateAction<ToolExecutionCard[]>>;
  setIsStreaming: React.Dispatch<React.SetStateAction<boolean>>;
  setActiveConvId: React.Dispatch<React.SetStateAction<number | null>>;
  setActiveConv: React.Dispatch<React.SetStateAction<ConversationDetailResponse | null>>;
  loadDraftsAndOptions: (convId?: number | null) => Promise<void>;
  loadConversations: () => Promise<void>;
  loadSideData: () => Promise<void>;
}

export function useAgentChatStream(args: UseAgentChatStreamArgs) {
  return useCallback(() => {
    const attIds = args.pendingAttachments.map((a) => a.id);
    if ((!args.inputMsg.trim() && attIds.length === 0) || args.isStreaming || args.sendingRef.current || args.isUploading) {
      return;
    }
    args.sendingRef.current = true;
    args.streamingConvIdRef.current = args.activeConvId;
    const controller = new AbortController();
    args.abortRef.current = controller;

    const userText = args.inputMsg.trim();
    const activeReply = args.replyTarget;
    args.setInputMsg("");
    args.setReplyTarget(null);
    args.setHighlightedMessageId(null);
    args.clearPending();
    const optimisticBase = userText || `已傳送 ${attIds.length} 個附件…`;
    args.setOptimisticUserMsg(
      activeReply ? buildOptimisticReplyMessage(activeReply, optimisticBase) : optimisticBase
    );
    args.setStreamingDelta("");
    args.setStreamingAttachments([]);
    args.setStreamingReceipts([]);
    args.setStreamingSticker(null);
    args.setRevealingMessageId(null);
    args.setLiveTools([]);
    args.setIsStreaming(true);

    let resolvedConvId = args.activeConvId;
    const isHeavyBatch = attIds.length >= 5;
    let heavyShown = false;
    const triggerHeavyOnce = () => {
      if (!isHeavyBatch || heavyShown) return;
      heavyShown = true;
      useAvatarStore.getState().triggerLifeEvent("heavy_attachments", { attachmentCount: attIds.length });
    };

    void agentApi
      .streamChat(
        {
          message: userText,
          conversation_id: args.activeConvId ?? undefined,
          channel: "main",
          attachment_ids: attIds.length > 0 ? attIds : undefined,
          reply_to_message_id: activeReply?.messageId,
          reply_to_snippet: activeReply?.snippet,
        },
        {
          onMeta: (data) => {
            resolvedConvId = data.conversation_id;
            args.streamingConvIdRef.current = data.conversation_id;
            if (args.activeConvId === null) {
              args.setActiveConvId(data.conversation_id);
              void args.loadConversations();
            }
          },
          onDelta: (delta) => args.setStreamingDelta((prev) => prev + delta),
          onToolCall: (tc) =>
            args.setLiveTools((prev) => [
              ...prev,
              { id: tc.id, tool_name: tc.tool_name, arguments: tc.arguments, result: null },
            ]),
          onToolResult: (res) =>
            args.setLiveTools((prev) =>
              prev.map((t) =>
                (t.id ? t.id === res.id : t.tool_name === res.tool_name) ? { ...t, result: res.result } : t
              )
            ),
          onDraft: () => {
            void args.loadDraftsAndOptions(resolvedConvId);
          },
          onAssistantAttachments: (atts) => args.setStreamingAttachments(atts),
          onToolReceipts: (receipts) => args.setStreamingReceipts(receipts),
          onAssistantSticker: (sticker) => args.setStreamingSticker(sticker),
          onAvatarCue: (cue) => {
            if (isHeavyBatch) {
              triggerHeavyOnce();
              window.setTimeout(() => useAvatarStore.getState().applyServerAvatarCue(cue), 1600);
            } else {
              useAvatarStore.getState().applyServerAvatarCue(cue);
            }
          },
          onDone: async (doneData) => {
            triggerHeavyOnce();
            const targetId = doneData.conversation_id || resolvedConvId;
            const detail = targetId ? await agentApi.getConversationDetail(targetId).catch(() => null) : null;
            args.streamingConvIdRef.current = null;
            args.sendingRef.current = false;
            if (targetId) args.setActiveConvId(targetId);
            if (detail) {
              const patched = doneData.message_id
                ? {
                    ...detail,
                    messages: detail.messages.map((m) =>
                      m.id === doneData.message_id
                        ? {
                            ...m,
                            bubbles:
                              Array.isArray(doneData.bubbles) && doneData.bubbles.length > 0
                                ? doneData.bubbles
                                : m.bubbles,
                            tool_receipts:
                              m.tool_receipts && m.tool_receipts.length > 0
                                ? m.tool_receipts
                                : doneData.tool_receipts,
                            sticker: m.sticker ?? doneData.sticker ?? null,
                          }
                        : m
                    ),
                  }
                : detail;
              args.setActiveConv(patched);
              if (doneData.message_id && Array.isArray(doneData.bubbles) && doneData.bubbles.length > 1) {
                args.setRevealingMessageId(doneData.message_id);
              }
            }
            args.setOptimisticUserMsg(null);
            args.setStreamingDelta("");
            args.setStreamingAttachments([]);
            args.setStreamingReceipts([]);
            args.setStreamingSticker(null);
            args.setIsStreaming(false);
            void args.loadDraftsAndOptions(targetId);
            void args.loadConversations();
            void args.loadSideData();
          },
          onError: (err) => {
            args.streamingConvIdRef.current = null;
            args.sendingRef.current = false;
            args.setOptimisticUserMsg(null);
            args.setStreamingAttachments([]);
            args.setStreamingReceipts([]);
            args.setStreamingSticker(null);
            args.setIsStreaming(false);
            args.setStreamingDelta(`[通訊異常: ${err.message}]`);
          },
        },
        { signal: controller.signal }
      )
      .finally(() => {
        if (args.abortRef.current === controller) args.abortRef.current = null;
        if (args.sendingRef.current) {
          args.streamingConvIdRef.current = null;
          args.sendingRef.current = false;
          args.setIsStreaming(false);
        }
      });
  }, [args]);
}
