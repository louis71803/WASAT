import type React from "react";
import {
  agentApi,
  type ConversationDetailResponse,
  type ConversationSummary,
  type PersonaResponse,
  type ToolExecutionCard,
} from "@/api/agent";
import { attachmentsApi, type AttachmentSummary } from "@/api/attachments";
import {
  financeApi,
  type TransactionDraftConfirmRequest,
  type TransactionDraftResponse,
} from "@/api/finance";
import { useAvatarStore } from "@/stores/useAvatarStore";

interface UseAgentThreadActionsArgs {
  activeConvId: number | null;
  activePersona: PersonaResponse | null;
  pendingDrafts: TransactionDraftResponse[];
  abortRef: React.RefObject<AbortController | null>;
  sendingRef: React.RefObject<boolean>;
  streamingConvIdRef: React.RefObject<number | null>;
  initializedRef: React.RefObject<boolean>;
  setIsStreaming: React.Dispatch<React.SetStateAction<boolean>>;
  setActiveTab: React.Dispatch<React.SetStateAction<"chat" | "diary">>;
  setActiveConvId: React.Dispatch<React.SetStateAction<number | null>>;
  setActiveConv: React.Dispatch<React.SetStateAction<ConversationDetailResponse | null>>;
  setPendingDrafts: React.Dispatch<React.SetStateAction<TransactionDraftResponse[]>>;
  setLiveTools: React.Dispatch<React.SetStateAction<ToolExecutionCard[]>>;
  setOptimisticUserMsg: React.Dispatch<React.SetStateAction<string | null>>;
  setStreamingDelta: React.Dispatch<React.SetStateAction<string>>;
  loadConversations: (includeArch?: boolean) => Promise<void>;
  loadDraftsAndOptions: (convId?: number | null) => Promise<void>;
}

export function useAgentThreadActions({
  activeConvId,
  activePersona,
  pendingDrafts,
  abortRef,
  sendingRef,
  streamingConvIdRef,
  initializedRef,
  setIsStreaming,
  setActiveTab,
  setActiveConvId,
  setActiveConv,
  setPendingDrafts,
  setLiveTools,
  setOptimisticUserMsg,
  setStreamingDelta,
  loadConversations,
  loadDraftsAndOptions,
}: UseAgentThreadActionsArgs) {
  const handleTogglePin = async (c: ConversationSummary) => {
    await agentApi.updateConversation(c.id, { is_pinned: !c.is_pinned });
    await loadConversations();
  };

  const handleRenameConversation = async (c: ConversationSummary, title: string) => {
    const updated = await agentApi.updateConversation(c.id, { title });
    if (activeConvId === c.id) {
      setActiveConv((prev) => (prev ? { ...prev, title: updated.title } : prev));
    }
    await loadConversations();
  };

  const handleToggleArchive = async (c: ConversationSummary) => {
    await agentApi.updateConversation(c.id, { is_archived: !c.is_archived });
    await loadConversations();
  };

  const handleDeleteConversation = async (c: ConversationSummary) => {
    if (!window.confirm(`確定要刪除會話「${c.title}」嗎？此操作無法還原（但會保留 L1 記憶）。`)) return;
    await agentApi.deleteConversation(c.id);
    if (activeConvId === c.id) {
      setActiveConvId(null);
      setActiveConv(null);
    }
    await loadConversations();
  };

  const handleNewChat = async () => {
    abortRef.current?.abort();
    sendingRef.current = false;
    streamingConvIdRef.current = null;
    setIsStreaming(false);
    initializedRef.current = true;
    const rotated = await agentApi.rotateDailyConversation(activePersona?.id).catch(() => null);
    setPendingDrafts([]);
    setLiveTools([]);
    setOptimisticUserMsg(null);
    setStreamingDelta("");
    setActiveTab("chat");
    setActiveConvId(rotated ? rotated.id : null);
    setActiveConv(rotated ? await agentApi.getConversationDetail(rotated.id).catch(() => null) : null);
    await loadConversations();
  };

  const handleConfirmDraft = async (id: number, overrides?: TransactionDraftConfirmRequest) => {
    const targetDraft = pendingDrafts.find((d) => d.id === id);
    await financeApi.confirmDraft(id, overrides);
    useAvatarStore.getState().triggerLifeEvent("expense", {
      category: overrides?.category ?? targetDraft?.category,
      title: overrides?.title ?? targetDraft?.title,
    });
    await loadDraftsAndOptions();
  };

  const handleCancelDraft = async (id: number) => {
    await financeApi.cancelDraft(id);
    await loadDraftsAndOptions();
  };

  const handleTogglePinAttachment = async (att: AttachmentSummary) => {
    const updated = await attachmentsApi.patch(att.id, { is_pinned: !att.is_pinned }).catch(() => null);
    if (!updated) return;
    setActiveConv((prev) =>
      prev
        ? {
            ...prev,
            messages: prev.messages.map((m) => ({
              ...m,
              attachments: m.attachments?.map((a) => (a.id === updated.id ? updated : a)),
            })),
          }
        : prev
    );
  };

  return {
    handleTogglePin,
    handleRenameConversation,
    handleToggleArchive,
    handleDeleteConversation,
    handleNewChat,
    handleConfirmDraft,
    handleCancelDraft,
    handleTogglePinAttachment,
  };
}
