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
  type TransactionDraftConfirmRequest,
} from "@/api/finance";
import { attachmentsApi, type AttachmentSummary } from "@/api/attachments";
import { AgentMemoryPanel } from "@/components/agent/AgentMemoryPanel";
import { ConversationSidebar } from "@/components/agent/ConversationSidebar";
import { AgentChatArea } from "@/components/agent/AgentChatArea";
import { useAgentPaneLayout } from "@/components/agent/useAgentPaneLayout";
import { usePendingAttachments } from "@/components/agent/usePendingAttachments";
import { usePersonaSwitch } from "@/components/agent/usePersonaSwitch";
import { AgentDiarySection } from "@/components/diary/AgentDiarySection";
import { useAppStore } from "@/stores/useAppStore";
import { useCubicStore } from "@/stores/useCubicStore";
import { useAvatarStore } from "@/stores/useAvatarStore";

export const AgentPage: React.FC = () => {
  const { appEnv, featureDiaryEnabled } = useAppStore();
  const { lastNotifyAt } = useCubicStore();
  const [activeTab, setActiveTab] = useState<"chat" | "diary">("chat");
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [showArchived, setShowArchived] = useState(false);
  const [activeConvId, setActiveConvId] = useState<number | null>(null);
  const [activeConv, setActiveConv] = useState<ConversationDetailResponse | null>(null);
  const [inputMsg, setInputMsg] = useState("");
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
        if (daily) setActiveConvId(daily.id);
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

  useEffect(() => { loadConversations(); loadSideData(); }, [loadConversations, loadSideData]);

  useEffect(() => {
    if (activeConvId !== null) agentApi.getConversationDetail(activeConvId).then(setActiveConv).catch(console.error);
    else setActiveConv(null);
    loadDraftsAndOptions(activeConvId);
  }, [activeConvId, loadDraftsAndOptions]);

  useEffect(() => {
    if (lastNotifyAt === 0 || isStreaming) return;
    loadDraftsAndOptions();
    if (activeConvId) agentApi.getConversationDetail(activeConvId).then(setActiveConv).catch(console.error);
  }, [lastNotifyAt, isStreaming, loadDraftsAndOptions, activeConvId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [activeConv?.messages, streamingDelta, streamingAttachments, liveTools, optimisticUserMsg]);

  useEffect(() => {
    useAvatarStore.getState().setAgentThinking(isStreaming);
    return () => useAvatarStore.getState().setAgentThinking(false);
  }, [isStreaming]);

  const handleToggleArchive = async (e: React.MouseEvent, c: ConversationSummary) => {
    e.stopPropagation();
    await agentApi.updateConversation(c.id, { is_archived: !c.is_archived });
    await loadConversations();
  };

  const handleDeleteConversation = async (e: React.MouseEvent, c: ConversationSummary) => {
    e.stopPropagation();
    if (!window.confirm(`確定要刪除會話「${c.title}」嗎？此操作無法還原（但會保留 L1 記憶）。`)) return;
    await agentApi.deleteConversation(c.id);
    if (activeConvId === c.id) { setActiveConvId(null); setActiveConv(null); }
    await loadConversations();
  };

  const handleNewChat = async () => {
    initializedRef.current = true;
    const rotated = await agentApi.rotateDailyConversation(activePersona?.id).catch(() => null);
    setPendingDrafts([]); setLiveTools([]); setOptimisticUserMsg(null); setActiveTab("chat");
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
      prev ? { ...prev, messages: prev.messages.map((m) => ({ ...m, attachments: m.attachments?.map((a) => (a.id === updated.id ? updated : a)) })) } : prev
    );
  };

  const executeSend = () => {
    const attIds = attState.pendingAttachments.map((a) => a.id);
    if ((!inputMsg.trim() && attIds.length === 0) || isStreaming || attState.isUploading) return;
    const userText = inputMsg.trim();
    setInputMsg(""); attState.clearPending();
    setOptimisticUserMsg(userText || `已傳送 ${attIds.length} 個附件…`);
    setStreamingDelta(""); setStreamingAttachments([]); setLiveTools([]); setIsStreaming(true);

    let resolvedConvId = activeConvId;
    const isHeavyBatch = attIds.length >= 5;
    let heavyShown = false;
    const triggerHeavyOnce = () => {
      if (!isHeavyBatch || heavyShown) return;
      heavyShown = true;
      useAvatarStore.getState().triggerLifeEvent("heavy_attachments", { attachmentCount: attIds.length });
    };
    agentApi.streamChat(
      { message: userText, conversation_id: activeConvId ?? undefined, channel: "main", attachment_ids: attIds.length > 0 ? attIds : undefined },
      {
        onMeta: (data) => { resolvedConvId = data.conversation_id; if (!activeConvId) { setActiveConvId(data.conversation_id); loadConversations(); } },
        onDelta: (delta) => setStreamingDelta((prev) => prev + delta),
        onToolCall: (tc) => setLiveTools((prev) => [...prev, { tool_name: tc.tool_name, arguments: tc.arguments, result: null }]),
        onToolResult: (res) => setLiveTools((prev) => prev.map((t) => (t.tool_name === res.tool_name ? { ...t, result: res.result } : t))),
        onDraft: () => loadDraftsAndOptions(resolvedConvId),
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
          if (targetId) { setActiveConvId(targetId); setActiveConv(await agentApi.getConversationDetail(targetId)); }
          setOptimisticUserMsg(null); setStreamingDelta(""); setStreamingAttachments([]); setIsStreaming(false);
          loadDraftsAndOptions(targetId); loadConversations(); loadSideData();
        },
        onError: (err) => {
          setOptimisticUserMsg(null); setStreamingAttachments([]); setIsStreaming(false);
          setStreamingDelta(`[通訊異常: ${err.message}]`);
        },
      }
    );
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.nativeEvent.isComposing) return;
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
          showDiaryTab={featureDiaryEnabled} onNewChat={handleNewChat}
          onSelectConv={(id) => { setActiveConvId(id); setActiveTab("chat"); }}
          onToggleShowArchived={() => { const next = !showArchived; setShowArchived(next); loadConversations(next); }}
          onToggleArchive={handleToggleArchive} onDeleteConv={handleDeleteConversation}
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
          onConfirmDraft={handleConfirmDraft} onCancelDraft={handleCancelDraft}
          pendingAttachments={attState.pendingAttachments} uploadProgress={attState.uploadProgress}
          uploadError={attState.uploadError} isUploading={attState.isUploading}
          onSelectFiles={attState.addFiles} onRemovePending={attState.removePending}
          onPaste={attState.handlePaste} onDrop={attState.handleDrop}
          onTogglePinAttachment={handleTogglePinAttachment}
          leftSidebarOpen={leftOpen} rightSidebarOpen={rightOpen}
          onToggleLeftSidebar={toggleLeft} onToggleRightSidebar={toggleRight}
          personas={personas} activePersona={activePersona}
          switchingPersona={switchingPersona} onSelectPersona={handlePersonaSwitched}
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
