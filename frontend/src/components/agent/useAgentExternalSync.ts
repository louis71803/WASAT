import { useEffect, useRef } from "react";
import { agentApi, type ConversationDetailResponse } from "@/api/agent";
import { useCubicStore } from "@/stores/useCubicStore";

interface UseAgentExternalSyncArgs {
  activeConvId: number | null;
  isStreaming: boolean;
  disabled?: boolean;
  sendingRef: React.RefObject<boolean>;
  setActiveConv: React.Dispatch<React.SetStateAction<ConversationDetailResponse | null>>;
  loadDraftsAndOptions: (convId?: number | null) => Promise<void>;
  loadConversations: (includeArch?: boolean) => Promise<void>;
}

const IDLE_POLL_MS = 12_000;

function sameMessagesSignature(
  a: ConversationDetailResponse | null,
  b: ConversationDetailResponse
): boolean {
  if (!a || a.id !== b.id || a.messages.length !== b.messages.length) return false;
  const lastA = a.messages[a.messages.length - 1];
  const lastB = b.messages[b.messages.length - 1];
  return (lastA?.id ?? 0) === (lastB?.id ?? 0) && a.title === b.title;
}

export function useAgentExternalSync({
  activeConvId,
  isStreaming,
  disabled = false,
  sendingRef,
  setActiveConv,
  loadDraftsAndOptions,
  loadConversations,
}: UseAgentExternalSyncArgs): void {
  const lastNotifyAt = useCubicStore((s) => s.lastNotifyAt);
  const lastFinanceAt = useCubicStore((s) => s.lastFinanceAt);
  const prevNotifyRef = useRef(lastNotifyAt);
  const prevFinanceRef = useRef(lastFinanceAt);

  useEffect(() => {
    const notifyChanged = lastNotifyAt > 0 && lastNotifyAt !== prevNotifyRef.current;
    const financeChanged = lastFinanceAt > 0 && lastFinanceAt !== prevFinanceRef.current;
    if (!notifyChanged && !financeChanged) return;
    prevNotifyRef.current = lastNotifyAt;
    prevFinanceRef.current = lastFinanceAt;

    if (disabled || isStreaming || sendingRef.current) return;
    void loadDraftsAndOptions(activeConvId);
    if (activeConvId !== null) {
      void agentApi
        .getConversationDetail(activeConvId)
        .then((detail) => setActiveConv((prev) => (sameMessagesSignature(prev, detail) ? prev : detail)))
        .catch(() => null);
    } else if (notifyChanged) {
      void loadConversations();
    }
  }, [
    activeConvId,
    disabled,
    isStreaming,
    lastFinanceAt,
    lastNotifyAt,
    loadConversations,
    loadDraftsAndOptions,
    sendingRef,
    setActiveConv,
  ]);

  useEffect(() => {
    if (disabled || activeConvId === null || isStreaming) return;

    const syncQuietly = () => {
      if (document.visibilityState !== "visible" || sendingRef.current) return;
      void loadDraftsAndOptions(activeConvId);
      void agentApi
        .getConversationDetail(activeConvId)
        .then((detail) => {
          if (sendingRef.current) return;
          setActiveConv((prev) => (sameMessagesSignature(prev, detail) ? prev : detail));
        })
        .catch(() => null);
    };

    const timer = window.setInterval(syncQuietly, IDLE_POLL_MS);
    window.addEventListener("focus", syncQuietly);
    document.addEventListener("visibilitychange", syncQuietly);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("focus", syncQuietly);
      document.removeEventListener("visibilitychange", syncQuietly);
    };
  }, [activeConvId, disabled, isStreaming, loadDraftsAndOptions, sendingRef, setActiveConv]);
}
