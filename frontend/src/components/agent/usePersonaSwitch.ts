import { useCallback, useState } from "react";
import {
  agentApi,
  type ConversationDetailResponse,
  type PersonaResponse,
  type ToolExecutionCard,
} from "@/api/agent";
import type { TransactionDraftResponse } from "@/api/finance";
import { useAvatarStore } from "@/stores/useAvatarStore";

export interface PersonaSwitchOptions {
  syncAvatar?: boolean;
  activateIfNeeded?: boolean;
}

export function applyPersonaAvatarIfBound(avatarPackId?: string | null): void {
  const cleanId = (avatarPackId ?? "").trim();
  if (!cleanId) return;
  const store = useAvatarStore.getState();
  const matched = store.catalog.find((p) => p.id.toLowerCase() === cleanId.toLowerCase());
  if (matched) {
    store.selectPack(matched.id);
  }
}

interface UsePersonaSwitchArgs {
  activeConvId: number | null;
  setActiveConvId: (id: number | null) => void;
  setActiveConv: (conv: ConversationDetailResponse | null) => void;
  setPendingDrafts: (drafts: TransactionDraftResponse[]) => void;
  setLiveTools: (tools: ToolExecutionCard[]) => void;
  setOptimisticUserMsg: (msg: string | null) => void;
  loadConversations: () => Promise<void>;
  loadSideData: () => Promise<void>;
}

export function usePersonaSwitch({
  activeConvId,
  setActiveConvId,
  setActiveConv,
  setPendingDrafts,
  setLiveTools,
  setOptimisticUserMsg,
  loadConversations,
  loadSideData,
}: UsePersonaSwitchArgs) {
  const [switchingPersona, setSwitchingPersona] = useState(false);

  const handlePersonaSwitched = useCallback(
    async (nextPersona: PersonaResponse, options?: PersonaSwitchOptions) => {
      setSwitchingPersona(true);
      try {
        if (options?.syncAvatar !== false) {
          applyPersonaAvatarIfBound(nextPersona.avatar_pack_id);
        }

        if (!nextPersona.is_active && options?.activateIfNeeded !== false) {
          await agentApi.updatePersona(nextPersona.id, { is_active: true });
        }

        const [daily] = await Promise.all([
          agentApi.getDailyConversation(nextPersona.id).catch(() => null),
          loadSideData(),
        ]);

        setOptimisticUserMsg(null);
        setLiveTools([]);
        if (daily) {
          if (daily.id !== activeConvId) {
            setActiveConvId(daily.id);
          } else {
            const detail = await agentApi.getConversationDetail(daily.id).catch(() => null);
            setActiveConv(detail);
          }
        } else {
          setActiveConvId(null);
          setActiveConv(null);
          setPendingDrafts([]);
        }
        await loadConversations();
      } finally {
        setSwitchingPersona(false);
      }
    },
    [
      activeConvId,
      loadConversations,
      loadSideData,
      setActiveConv,
      setActiveConvId,
      setLiveTools,
      setOptimisticUserMsg,
      setPendingDrafts,
    ]
  );

  return { handlePersonaSwitched, switchingPersona };
}
