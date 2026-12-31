import { useCallback, type Dispatch, type MutableRefObject, type SetStateAction } from "react";
import {
  agentApi,
  type ConversationDetailResponse,
  type ConversationSummary,
  type PersonaResponse,
  type ProfileFactResponse,
} from "@/api/agent";
import { financeApi, type FinanceOptionsResponse, type TransactionDraftResponse } from "@/api/finance";
import type { AgentSubTab } from "@/utils/navigation";

interface UseAgentBootstrapArgs {
  showArchived: boolean;
  activeConvId: number | null;
  featureDiaryEnabled: boolean;
  initializedRef: MutableRefObject<boolean>;
  sendingRef: MutableRefObject<boolean>;
  setConversations: Dispatch<SetStateAction<ConversationSummary[]>>;
  setActiveConvId: Dispatch<SetStateAction<number | null>>;
  setActiveConv: Dispatch<SetStateAction<ConversationDetailResponse | null>>;
  setHighlightedMessageId: Dispatch<SetStateAction<number | null>>;
  setPendingDrafts: Dispatch<SetStateAction<TransactionDraftResponse[]>>;
  setFinanceOpts: Dispatch<SetStateAction<FinanceOptionsResponse | null>>;
  setProfileFacts: Dispatch<SetStateAction<ProfileFactResponse[]>>;
  setPersonas: Dispatch<SetStateAction<PersonaResponse[]>>;
  setActiveTab: Dispatch<SetStateAction<AgentSubTab>>;
  openDiaryById: (diaryId: number) => Promise<void>;
}

export function useAgentBootstrap({
  showArchived,
  activeConvId,
  featureDiaryEnabled,
  initializedRef,
  sendingRef,
  setConversations,
  setActiveConvId,
  setActiveConv,
  setHighlightedMessageId,
  setPendingDrafts,
  setFinanceOpts,
  setProfileFacts,
  setPersonas,
  setActiveTab,
  openDiaryById,
}: UseAgentBootstrapArgs) {
  const loadConversations = useCallback(
    async (includeArch = showArchived) => {
      const [list, daily] = await Promise.all([
        agentApi.getConversations(includeArch).catch(() => []),
        !initializedRef.current ? agentApi.getDailyConversation().catch(() => null) : Promise.resolve(null),
      ]);
      setConversations(list);
      if (!initializedRef.current) {
        initializedRef.current = true;
        if (daily && !sendingRef.current) setActiveConvId(daily.id);
      }
    },
    [showArchived, initializedRef, sendingRef, setConversations, setActiveConvId]
  );

  const loadDraftsAndOptions = useCallback(
    async (convId = activeConvId) => {
      const optsPromise = financeApi.getOptions().catch(() => null);
      if (convId === null) {
        setPendingDrafts([]);
        const opts = await optsPromise;
        if (opts) setFinanceOpts(opts);
        return;
      }
      const [drafts, opts] = await Promise.all([
        financeApi.listDrafts("pending", convId).catch(() => []),
        optsPromise,
      ]);
      setPendingDrafts(drafts);
      if (opts) setFinanceOpts(opts);
    },
    [activeConvId, setPendingDrafts, setFinanceOpts]
  );

  const loadSideData = useCallback(async () => {
    const [facts, personList] = await Promise.all([
      agentApi.getMemoryProfile().catch(() => []),
      agentApi.getPersonas().catch(() => []),
    ]);
    setProfileFacts(facts);
    setPersonas(personList);
  }, [setProfileFacts, setPersonas]);

  const handleJumpToMessage = useCallback(
    async (conversationId: number, messageId: number) => {
      if (sendingRef.current) return;
      setActiveTab("chat");
      const detail = await agentApi.getConversationDetail(conversationId).catch(() => null);
      if (!detail) return;
      setActiveConvId(conversationId);
      setActiveConv(detail);
      setHighlightedMessageId(messageId);
    },
    [sendingRef, setActiveTab, setActiveConvId, setActiveConv, setHighlightedMessageId]
  );

  const handleJumpToDiary = useCallback(
    async (diaryId: number) => {
      if (!featureDiaryEnabled) return;
      setActiveTab("diary");
      await openDiaryById(diaryId);
    },
    [featureDiaryEnabled, setActiveTab, openDiaryById]
  );

  return {
    loadConversations,
    loadDraftsAndOptions,
    loadSideData,
    handleJumpToMessage,
    handleJumpToDiary,
  };
}
