import React, { useState, useEffect, useRef, useCallback } from "react";
import {
  agentApi,
  type ConversationSummary,
  type ConversationDetailResponse,
  type ProfileFactResponse,
  type PersonaResponse,
  type ToolExecutionCard,
} from "@/api/agent";
import {
  financeApi,
  type TransactionDraftResponse,
  type FinanceOptionsResponse,
} from "@/api/finance";
import type { AttachmentSummary } from "@/api/attachments";
import { AgentMemoryPanel } from "@/components/agent/AgentMemoryPanel";
import { ConversationSidebar } from "@/components/agent/ConversationSidebar";
import { AgentChatArea } from "@/components/agent/AgentChatArea";
import { buildOptimisticReplyMessage, type ReplyTarget } from "@/components/agent/replyQuoteParser";
import { useAgentExternalSync } from "@/components/agent/useAgentExternalSync";
import { useAgentPaneLayout } from "@/components/agent/useAgentPaneLayout";
import { useAgentThreadActions } from "@/components/agent/useAgentThreadActions";
import { usePendingAttachments } from "@/components/agent/usePendingAttachments";
import { usePersonaSwitch } from "@/components/agent/usePersonaSwitch";
import { AgentDiarySection } from "@/components/diary/AgentDiarySection";
import { useAppStore } from "@/stores/useAppStore";
import { useAvatarStore } from "@/stores/useAvatarStore";

export const AgentPage: React.FC = () => {
  const { appEnv, featureDiaryEnabled } = useAppStore();
  const [activeTab, setActiveTab] = useState<"chat" | "diary">("chat");
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [showArchived, setShowArchived] = useState(false);
  const [activeConvId, setActiveConvId] = useState<number | null>(null);
  const [activeConv, setActiveConv] = useState<ConversationDetailResponse | null>(null);
  const [inputMsg, setInputMsg] = useState("");
  const [replyTarget, setReplyTarget] = useState<ReplyTarget | null>(null);
  const [optimisticUserMsg, setOptimisticUserMsg] = useState<string | null>(null);
  const [streamingDelta, setStreamingDelta] = useState("");
  const [streamingAttachments, setStreamingAttachments] = useState<AttachmentSummary[]>([]);
  const [liveTools, setLiveTools] = useState<ToolExecutionCard[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const { leftOpen, rightOpen, toggleLeft, toggleRight } = useAgentPaneLayout();
  const [pendingDrafts, setPendingDrafts] = useState<TransactionDraftResponse[]>([]);
  const [financeOpts, setFinanceOpts] = useState<FinanceOptionsResponse | null>(null);
  const [profileFacts, setProfileFacts] = useState<ProfileFactResponse[]>([]);
  const [personas, setPersonas] = useState<PersonaResponse[]>([]);

  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const initializedRef = useRef(false);
  const sendingRef = useRef(false);
  const streamingConvIdRef = useRef<number | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const attState = usePendingAttachments(activeConvId);
  const activePersona = personas.find((p) => p.is_active) ?? personas[0] ?? null;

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
    [showArchived]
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
    [activeConvId]
  );

  const loadSideData = useCallback(async () => {
    const [facts, personList] = await Promise.all([
      agentApi.getMemoryProfile().catch(() => []),
      agentApi.getPersonas().catch(() => []),
    ]);
    setProfileFacts(facts);
    setPersonas(personList);
  }, []);

  const { handlePersonaSwitched, switchingPersona } = usePersonaSwitch({
    activeConvId, setActiveConvId, setActiveConv, setPendingDrafts,
    setLiveTools, setOptimisticUserMsg, loadConversations, loadSideData,
  });

  const actions = useAgentThreadActions({
    activeConvId, activePersona, pendingDrafts, abortRef, sendingRef,
    streamingConvIdRef, initializedRef, setIsStreaming, setActiveTab,
    setActiveConvId, setActiveConv, setPendingDrafts, setLiveTools,
    setOptimisticUserMsg, setStreamingDelta, loadConversations, loadDraftsAndOptions,
  });

  useEffect(() => { void loadConversations(); void loadSideData(); }, [loadConversations, loadSideData]);

  useEffect(() => {
    if (activeConvId !== null) {
      if (streamingConvIdRef.current !== activeConvId) {
        agentApi.getConversationDetail(activeConvId).then(setActiveConv).catch(console.error);
      }
    } else if (!sendingRef.current) {
      setActiveConv(null);
    }
    void loadDraftsAndOptions(activeConvId);
  }, [activeConvId, loadDraftsAndOptions]);

  useAgentExternalSync({
    activeConvId, isStreaming, sendingRef, setActiveConv, loadDraftsAndOptions, loadConversations,
  });

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [activeConv?.messages, streamingDelta, streamingAttachments, liveTools, optimisticUserMsg]);

  useEffect(() => {
    useAvatarStore.getState().setAgentThinking(isStreaming);
    return () => useAvatarStore.getState().setAgentThinking(false);
  }, [isStreaming]);

  useEffect(() => () => { abortRef.current?.abort(); }, []);
  useEffect(() => { setReplyTarget(null); }, [activeConvId, activePersona?.id]);

  const handleReplyBubble = useCallback((target: ReplyTarget) => {
    setReplyTarget(target);
    window.requestAnimationFrame(() => textareaRef.current?.focus());
  }, []);

  const executeSend = () => {
    const attIds = attState.pendingAttachments.map((a) => a.id);
    if ((!inputMsg.trim() && attIds.length === 0) || isStreaming || sendingRef.current || attState.isUploading) return;
    sendingRef.current = true;
    streamingConvIdRef.current = activeConvId;
    const controller = new AbortController();
    abortRef.current = controller;

    const userText = inputMsg.trim();
    const activeReply = replyTarget;
    setInputMsg(""); setReplyTarget(null); attState.clearPending();
    const optimisticBase = userText || `已傳送 ${attIds.length} 個附件…`;
    setOptimisticUserMsg(activeReply ? buildOptimisticReplyMessage(activeReply, optimisticBase) : optimisticBase);
    setStreamingDelta(""); setStreamingAttachments([]); setLiveTools([]); setIsStreaming(true);

    let resolvedConvId = activeConvId;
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
          conversation_id: activeConvId ?? undefined,
          channel: "main",
          attachment_ids: attIds.length > 0 ? attIds : undefined,
          reply_to_message_id: activeReply?.messageId,
          reply_to_snippet: activeReply?.snippet,
        },
        {
          onMeta: (data) => {
            resolvedConvId = data.conversation_id;
            streamingConvIdRef.current = data.conversation_id;
            if (activeConvId === null) { setActiveConvId(data.conversation_id); void loadConversations(); }
          },
          onDelta: (delta) => setStreamingDelta((prev) => prev + delta),
          onToolCall: (tc) => setLiveTools((prev) => [...prev, { id: tc.id, tool_name: tc.tool_name, arguments: tc.arguments, result: null }]),
          onToolResult: (res) =>
            setLiveTools((prev) => prev.map((t) => ((t.id ? t.id === res.id : t.tool_name === res.tool_name) ? { ...t, result: res.result } : t))),
          onDraft: () => { void loadDraftsAndOptions(resolvedConvId); },
          onAssistantAttachments: (atts) => setStreamingAttachments(atts),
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
            streamingConvIdRef.current = null;
            sendingRef.current = false;
            if (targetId) setActiveConvId(targetId);
            if (detail) setActiveConv(detail);
            setOptimisticUserMsg(null); setStreamingDelta(""); setStreamingAttachments([]); setIsStreaming(false);
            void loadDraftsAndOptions(targetId); void loadConversations(); void loadSideData();
          },
          onError: (err) => {
            streamingConvIdRef.current = null;
            sendingRef.current = false;
            setOptimisticUserMsg(null); setStreamingAttachments([]); setIsStreaming(false);
            setStreamingDelta(`[通訊異常: ${err.message}]`);
          },
        },
        { signal: controller.signal }
      )
      .finally(() => {
        if (abortRef.current === controller) abortRef.current = null;
        if (sendingRef.current) {
          streamingConvIdRef.current = null;
          sendingRef.current = false;
          setIsStreaming(false);
        }
      });
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.nativeEvent.isComposing || e.keyCode === 229) return;
    if (e.key === "Escape" && replyTarget) { e.preventDefault(); setReplyTarget(null); return; }
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); executeSend(); }
  };

  const isDiaryView = activeTab === "diary" && featureDiaryEnabled;
  const showLeftSidebar = leftOpen || isDiaryView;

  return (
    <div className="max-w-7xl mx-auto h-[calc(100vh-2rem)] md:h-[calc(100vh-3rem)] flex gap-4">
      {showLeftSidebar && (
        <ConversationSidebar
          conversations={conversations} activeConvId={activeConvId} showArchived={showArchived}
          showPersonaBadges={personas.length >= 2} activeTab={activeTab} onTabChange={setActiveTab}
          showDiaryTab={featureDiaryEnabled} onNewChat={actions.handleNewChat}
          onSelectConv={(id) => { if (!sendingRef.current) { setActiveConvId(id); setActiveTab("chat"); } }}
          onToggleShowArchived={() => { const next = !showArchived; setShowArchived(next); void loadConversations(next); }}
          onToggleArchive={actions.handleToggleArchive} onDeleteConv={actions.handleDeleteConversation}
        />
      )}

      {isDiaryView ? (
        <AgentDiarySection />
      ) : (
        <AgentChatArea
          activeConv={activeConv} optimisticUserMsg={optimisticUserMsg}
          streamingDelta={streamingDelta} streamingAttachments={streamingAttachments}
          isStreaming={isStreaming} appEnv={appEnv} liveTools={liveTools}
          pendingDrafts={pendingDrafts} financeOpts={financeOpts}
          inputMsg={inputMsg} textareaRef={textareaRef} messagesEndRef={messagesEndRef}
          onChangeInput={setInputMsg} onKeyDown={handleKeyDown} onSend={executeSend}
          onConfirmDraft={actions.handleConfirmDraft} onCancelDraft={actions.handleCancelDraft}
          pendingAttachments={attState.pendingAttachments} uploadProgress={attState.uploadProgress}
          uploadError={attState.uploadError} isUploading={attState.isUploading}
          onSelectFiles={attState.addFiles} onRemovePending={attState.removePending}
          onPaste={attState.handlePaste} onDrop={attState.handleDrop}
          onTogglePinAttachment={actions.handleTogglePinAttachment}
          leftSidebarOpen={leftOpen} rightSidebarOpen={rightOpen}
          onToggleLeftSidebar={toggleLeft} onToggleRightSidebar={toggleRight}
          personas={personas} activePersona={activePersona}
          switchingPersona={switchingPersona} onSelectPersona={handlePersonaSwitched}
          replyTarget={replyTarget} onReplyBubble={handleReplyBubble} onCancelReply={() => setReplyTarget(null)}
        />
      )}

      {rightOpen && (
        <AgentMemoryPanel
          profileFacts={profileFacts} personas={personas} switchingPersona={switchingPersona}
          onRefresh={loadSideData} onPersonaSwitched={handlePersonaSwitched}
        />
      )}
    </div>
  );
};
