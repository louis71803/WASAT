import React, { useState, useEffect, useRef, useCallback } from "react";
import {
  agentApi,
  type ConversationSummary,
  type ConversationDetailResponse,
  type ProfileFactResponse,
  type PersonaResponse,
  type ToolExecutionCard,
  type ToolReceipt,
} from "@/api/agent";
import { financeApi, type TransactionDraftResponse, type FinanceOptionsResponse } from "@/api/finance";
import type { AttachmentSummary } from "@/api/attachments";
import type { MessageSticker } from "@/api/stickers";
import { AgentMemoryPanel } from "@/components/agent/AgentMemoryPanel";
import { ConversationSidebar } from "@/components/agent/ConversationSidebar";
import { AgentChatArea } from "@/components/agent/AgentChatArea";
import type { ReplyTarget } from "@/components/agent/replyQuoteParser";
import { useAgentChatStream } from "@/components/agent/useAgentChatStream";
import { useAgentExternalSync } from "@/components/agent/useAgentExternalSync";
import { useAgentPaneLayout } from "@/components/agent/useAgentPaneLayout";
import { useAgentThreadActions } from "@/components/agent/useAgentThreadActions";
import { usePendingAttachments } from "@/components/agent/usePendingAttachments";
import { usePersonaSwitch } from "@/components/agent/usePersonaSwitch";
import { DiarySidebar } from "@/components/diary/DiarySidebar";
import { DiaryWorkspace } from "@/components/diary/DiaryWorkspace";
import { useAgentDiary } from "@/components/diary/useAgentDiary";
import { useAppStore } from "@/stores/useAppStore";
import { useAvatarStore } from "@/stores/useAvatarStore";
import { buildAppPath, pushAppRoute, type AgentSubTab } from "@/utils/navigation";

interface AgentPageProps {
  subTab?: AgentSubTab;
  onSubTabChange?: (next: AgentSubTab) => void;
  onOpenSettingsWorker?: () => void;
}

export const AgentPage: React.FC<AgentPageProps> = ({
  subTab,
  onSubTabChange,
  onOpenSettingsWorker,
}) => {
  const { appEnv, featureDiaryEnabled } = useAppStore();
  const [localTab, setLocalTab] = useState<AgentSubTab>(subTab ?? "chat");
  const activeTab: AgentSubTab = subTab ?? localTab;
  const activeTabRef = useRef<AgentSubTab>(activeTab);
  activeTabRef.current = activeTab;

  const setActiveTab: React.Dispatch<React.SetStateAction<AgentSubTab>> = useCallback(
    (next) => {
      const resolved = typeof next === "function" ? next(activeTabRef.current) : next;
      activeTabRef.current = resolved;
      setLocalTab(resolved);
      if (onSubTabChange) onSubTabChange(resolved);
      else pushAppRoute(buildAppPath("agent", resolved));
    },
    [onSubTabChange]
  );
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [showArchived, setShowArchived] = useState(false);
  const [activeConvId, setActiveConvId] = useState<number | null>(null);
  const [activeConv, setActiveConv] = useState<ConversationDetailResponse | null>(null);
  const [highlightedMessageId, setHighlightedMessageId] = useState<number | null>(null);
  const [inputMsg, setInputMsg] = useState("");
  const [replyTarget, setReplyTarget] = useState<ReplyTarget | null>(null);
  const [optimisticUserMsg, setOptimisticUserMsg] = useState<string | null>(null);
  const [streamingDelta, setStreamingDelta] = useState("");
  const [streamingAttachments, setStreamingAttachments] = useState<AttachmentSummary[]>([]);
  const [streamingReceipts, setStreamingReceipts] = useState<ToolReceipt[]>([]);
  const [streamingSticker, setStreamingSticker] = useState<MessageSticker | null>(null);
  const [revealingMessageId, setRevealingMessageId] = useState<number | null>(null);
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
  const diary = useAgentDiary(featureDiaryEnabled);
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
      const [drafts, opts] = await Promise.all([financeApi.listDrafts("pending", convId).catch(() => []), optsPromise]);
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

  const executeSend = useAgentChatStream({
    activeConvId, inputMsg, replyTarget, isStreaming, isUploading: attState.isUploading,
    pendingAttachments: attState.pendingAttachments, abortRef, sendingRef, streamingConvIdRef,
    setInputMsg, setReplyTarget, setHighlightedMessageId, clearPending: attState.clearPending,
    setOptimisticUserMsg, setStreamingDelta, setStreamingAttachments, setStreamingReceipts,
    setStreamingSticker, setRevealingMessageId, setLiveTools, setIsStreaming,
    setActiveConvId, setActiveConv, loadDraftsAndOptions, loadConversations, loadSideData,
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
    if (!highlightedMessageId) {
      messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [activeConv?.messages, streamingDelta, streamingAttachments, liveTools, optimisticUserMsg, highlightedMessageId]);

  useEffect(() => {
    useAvatarStore.getState().setAgentThinking(isStreaming);
    return () => useAvatarStore.getState().setAgentThinking(false);
  }, [isStreaming]);

  useEffect(() => () => { abortRef.current?.abort(); }, []);
  useEffect(() => { setReplyTarget(null); setRevealingMessageId(null); }, [activeConvId, activePersona?.id]);
  useEffect(() => {
    if (!featureDiaryEnabled && activeTab === "diary") {
      pushAppRoute("/agent", true);
      setLocalTab("chat");
      onSubTabChange?.("chat");
    }
  }, [featureDiaryEnabled, activeTab, onSubTabChange]);

  const handleReplyBubble = useCallback((target: ReplyTarget) => {
    setReplyTarget(target);
    window.requestAnimationFrame(() => textareaRef.current?.focus());
  }, []);

  const handleJumpToMessage = useCallback(async (conversationId: number, messageId: number) => {
    if (sendingRef.current) return;
    setActiveTab("chat");
    const detail = await agentApi.getConversationDetail(conversationId).catch(() => null);
    if (!detail) return;
    setActiveConvId(conversationId);
    setActiveConv(detail);
    setHighlightedMessageId(messageId);
  }, []);

  const handleJumpToDiary = useCallback(
    async (diaryId: number) => {
      if (!featureDiaryEnabled) return;
      setActiveTab("diary");
      await diary.openDiaryById(diaryId);
    },
    [diary, featureDiaryEnabled]
  );

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.nativeEvent.isComposing || e.keyCode === 229) return;
    if (e.key === "Escape" && replyTarget) { e.preventDefault(); setReplyTarget(null); return; }
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); executeSend(); }
  };

  const isDiaryView = activeTab === "diary" && featureDiaryEnabled;

  return (
    <div data-agent-workspace="true" className="w-full h-[calc(100vh-1.75rem)] md:h-[calc(100vh-2rem)] flex gap-3.5">
      {leftOpen && (
        isDiaryView ? (
          <DiarySidebar
            entries={diary.entries} selectedId={diary.selectedEntry?.id ?? null}
            activeTab={activeTab} onTabChange={setActiveTab} showDiaryTab={featureDiaryEnabled}
            onSelect={diary.selectEntry} onNew={diary.startNewEntry}
            searchQuery={diary.searchQuery} onSearchChange={diary.setSearchQuery}
            selectedMonth={diary.selectedMonth} onMonthChange={diary.setSelectedMonth}
          />
        ) : (
          <ConversationSidebar
            conversations={conversations} activeConvId={activeConvId} showArchived={showArchived}
            showPersonaBadges={personas.length >= 2} activeTab={activeTab} onTabChange={setActiveTab}
            showDiaryTab={featureDiaryEnabled} onNewChat={actions.handleNewChat}
            onSelectConv={(id) => { if (!sendingRef.current) { setHighlightedMessageId(null); setActiveConvId(id); setActiveTab("chat"); } }}
            onToggleShowArchived={() => { const next = !showArchived; setShowArchived(next); void loadConversations(next); }}
            onTogglePin={actions.handleTogglePin} onRenameConv={actions.handleRenameConversation}
            onToggleArchive={actions.handleToggleArchive} onDeleteConv={actions.handleDeleteConversation}
            onJumpToMessage={(cid, mid) => void handleJumpToMessage(cid, mid)}
            onJumpToDiary={(did) => void handleJumpToDiary(did)}
          />
        )
      )}

      {isDiaryView ? (
        <DiaryWorkspace
          entry={diary.selectedEntry} isNew={diary.isNew}
          onSave={diary.handleSave} onDelete={diary.handleDelete} onRequestFeedback={diary.handleRequestFeedback}
          leftSidebarOpen={leftOpen} rightSidebarOpen={rightOpen}
          onToggleLeftSidebar={toggleLeft} onToggleRightSidebar={toggleRight}
        />
      ) : (
        <AgentChatArea
          activeConv={activeConv} optimisticUserMsg={optimisticUserMsg}
          streamingDelta={streamingDelta} streamingAttachments={streamingAttachments}
          streamingReceipts={streamingReceipts} streamingSticker={streamingSticker} revealingMessageId={revealingMessageId}
          onClearRevealing={() => setRevealingMessageId(null)}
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
          highlightedMessageId={highlightedMessageId} onClearHighlight={() => setHighlightedMessageId(null)}
        />
      )}

      {rightOpen && (
        <AgentMemoryPanel
          profileFacts={profileFacts} personas={personas} switchingPersona={switchingPersona}
          onRefresh={loadSideData} onPersonaSwitched={handlePersonaSwitched}
          onOpenSettingsWorker={onOpenSettingsWorker}
        />
      )}
    </div>
  );
};
