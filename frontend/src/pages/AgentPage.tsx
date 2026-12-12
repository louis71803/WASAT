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
import { DraftConfirmCard } from "@/components/agent/DraftConfirmCard";
import { AgentMemoryPanel } from "@/components/agent/AgentMemoryPanel";
import { ConversationSidebar } from "@/components/agent/ConversationSidebar";
import { ChatMessageBubble, DevToolDebugCard } from "@/components/agent/ChatMessageBubble";
import { AgentChatInput } from "@/components/agent/AgentChatInput";
import { useAppStore } from "@/stores/useAppStore";
import { useCubicStore } from "@/stores/useCubicStore";
import { Bot, Loader2 } from "lucide-react";

export const AgentPage: React.FC = () => {
  const { appEnv } = useAppStore();
  const { lastNotifyAt } = useCubicStore();

  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [showArchived, setShowArchived] = useState(false);
  const [activeConvId, setActiveConvId] = useState<number | null>(null);
  const [activeConv, setActiveConv] = useState<ConversationDetailResponse | null>(null);
  const [inputMsg, setInputMsg] = useState("");
  const [optimisticUserMsg, setOptimisticUserMsg] = useState<string | null>(null);
  const [streamingDelta, setStreamingDelta] = useState("");
  const [liveTools, setLiveTools] = useState<ToolExecutionCard[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);

  const [pendingDrafts, setPendingDrafts] = useState<TransactionDraftResponse[]>([]);
  const [financeOpts, setFinanceOpts] = useState<FinanceOptionsResponse | null>(null);
  const [profileFacts, setProfileFacts] = useState<ProfileFactResponse[]>([]);
  const [personas, setPersonas] = useState<PersonaResponse[]>([]);

  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  const loadConversations = useCallback(
    async (includeArch = showArchived) => {
      const list = await agentApi.getConversations(includeArch).catch(() => []);
      setConversations(list);
      if (list.length > 0 && activeConvId === null) {
        setActiveConvId(list[0].id);
      }
    },
    [showArchived, activeConvId]
  );

  const loadDraftsAndOptions = useCallback(
    async (convId = activeConvId) => {
      const [drafts, opts] = await Promise.all([
        financeApi.listDrafts("pending", convId).catch(() => []),
        financeApi.getOptions().catch(() => null),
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

  useEffect(() => {
    loadConversations();
    loadDraftsAndOptions(activeConvId);
    loadSideData();
  }, [loadConversations, loadDraftsAndOptions, loadSideData, activeConvId]);

  useEffect(() => {
    if (activeConvId !== null) {
      agentApi.getConversationDetail(activeConvId).then(setActiveConv).catch(console.error);
    } else {
      setActiveConv(null);
    }
    loadDraftsAndOptions(activeConvId);
  }, [activeConvId, loadDraftsAndOptions]);

  // Auto-refresh conversation when a proactive notification arrives
  useEffect(() => {
    if (lastNotifyAt === 0 || isStreaming) return;
    loadConversations();
    if (activeConvId !== null) {
      agentApi.getConversationDetail(activeConvId).then(setActiveConv).catch(() => null);
    }
  }, [lastNotifyAt, isStreaming, activeConvId, loadConversations]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [activeConv?.messages, optimisticUserMsg, streamingDelta, liveTools, pendingDrafts]);

  useEffect(() => {
    if (!textareaRef.current) return;
    textareaRef.current.style.height = "auto";
    textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 140)}px`;
  }, [inputMsg]);

  const handleToggleArchive = async (e: React.MouseEvent, c: ConversationSummary) => {
    e.stopPropagation();
    await agentApi.updateConversation(c.id, { is_archived: !c.is_archived });
    await loadConversations();
    if (!showArchived && !c.is_archived && activeConvId === c.id) {
      setActiveConvId(null);
      setActiveConv(null);
    }
  };

  const handleDeleteConversation = async (e: React.MouseEvent, c: ConversationSummary) => {
    e.stopPropagation();
    if (!window.confirm(`確定要刪除「${c.title}」對話紀錄嗎？（L1 記憶畫像將完整保留）`)) return;
    await agentApi.deleteConversation(c.id);
    if (activeConvId === c.id) {
      setActiveConvId(null);
      setActiveConv(null);
    }
    await loadConversations();
    await loadSideData();
  };

  const executeSend = async () => {
    if (!inputMsg.trim() || isStreaming) return;

    const message = inputMsg.trim();
    setInputMsg("");
    if (textareaRef.current) textareaRef.current.style.height = "auto";

    // 0ms Optimistic UI bubble
    setOptimisticUserMsg(message);
    setIsStreaming(true);
    setStreamingDelta("");
    setLiveTools([]);

    let targetConvId = activeConvId;

    await agentApi.streamChat(
      { message, conversation_id: activeConvId || undefined, channel: "web" },
      {
        onMeta: (data) => {
          targetConvId = data.conversation_id;
          setActiveConvId(data.conversation_id);
          loadConversations();
        },
        onDelta: (delta) => setStreamingDelta((prev) => prev + delta),
        onToolCall: (tc) =>
          setLiveTools((prev) => [...prev, { tool_name: tc.tool_name, arguments: tc.arguments, result: null }]),
        onToolResult: (tr) =>
          setLiveTools((prev) =>
            prev.map((item) =>
              item.tool_name === tr.tool_name && item.result === null ? { ...item, result: tr.result } : item
            )
          ),
        onDraft: (draft) => setPendingDrafts((prev) => [draft, ...prev.filter((d) => d.id !== draft.id)]),
        onDone: async () => {
          if (targetConvId) {
            const fresh = await agentApi.getConversationDetail(targetConvId).catch(() => null);
            if (fresh) setActiveConv(fresh);
          }
          setOptimisticUserMsg(null);
          setIsStreaming(false);
          setStreamingDelta("");
          loadDraftsAndOptions();
          loadSideData();
        },
        onError: (err) => {
          setOptimisticUserMsg(null);
          setIsStreaming(false);
          setStreamingDelta(`[通訊異常: ${err.message}]`);
        },
      }
    );
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.nativeEvent.isComposing) return;
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      executeSend();
    }
  };

  const handleConfirmDraft = async (
    draftId: number,
    overrides: TransactionDraftConfirmRequest
  ) => {
    await financeApi.confirmDraft(draftId, overrides);
    setPendingDrafts((prev) => prev.filter((d) => d.id !== draftId));
    await loadDraftsAndOptions();
  };

  const handleCancelDraft = async (draftId: number) => {
    await financeApi.cancelDraft(draftId);
    setPendingDrafts((prev) => prev.filter((d) => d.id !== draftId));
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-4 h-[calc(100vh-5rem)] flex gap-4">
      <ConversationSidebar
        conversations={conversations}
        activeConvId={activeConvId}
        showArchived={showArchived}
        onNewChat={() => {
          setActiveConvId(null);
          setActiveConv(null);
          setLiveTools([]);
          setOptimisticUserMsg(null);
        }}
        onSelectConv={(id) => setActiveConvId(id)}
        onToggleShowArchived={() => {
          const next = !showArchived;
          setShowArchived(next);
          loadConversations(next);
        }}
        onToggleArchive={handleToggleArchive}
        onDeleteConv={handleDeleteConversation}
      />

      {/* Main Chat Area */}
      <div className="flex-1 bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 flex flex-col overflow-hidden shadow-sm">
        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {(!activeConv?.messages || activeConv.messages.length === 0) &&
            !optimisticUserMsg &&
            !streamingDelta && (
              <div className="h-full flex flex-col items-center justify-center text-center text-slate-400 p-8 space-y-2">
                <Bot className="w-10 h-10 text-indigo-400 opacity-60" />
                <p className="text-sm font-semibold text-slate-600 dark:text-slate-300">
                  我是您的個人助理 W.A.S.A.T.
                </p>
                <p className="text-xs text-slate-400 max-w-sm">
                  支援跨時區排程、習慣打卡與多幣別記帳。記帳前會先產生待確認草稿卡片供您修改後入帳！
                </p>
              </div>
            )}

          {activeConv?.messages.map((m) => (
            <ChatMessageBubble key={m.id} role={m.role} content={m.content} />
          ))}

          {optimisticUserMsg && (
            <ChatMessageBubble role="user" content={optimisticUserMsg} />
          )}

          {appEnv === "development" &&
            liveTools.map((tc, idx) => <DevToolDebugCard key={idx} tool={tc} />)}

          {isStreaming && !streamingDelta && (
            <div className="flex items-center gap-2 text-xs text-slate-400 pl-1">
              <Loader2 className="w-3.5 h-3.5 animate-spin text-indigo-500" />
              <span>思考與處理中…</span>
            </div>
          )}

          {streamingDelta && (
            <ChatMessageBubble role="assistant" content={streamingDelta} isStreaming />
          )}

          {pendingDrafts.map((draft) => (
            <DraftConfirmCard
              key={draft.id}
              draft={draft}
              options={financeOpts}
              onConfirm={handleConfirmDraft}
              onCancel={handleCancelDraft}
            />
          ))}

          <div ref={messagesEndRef} />
        </div>

        {/* Input Bar */}
        <AgentChatInput
          inputMsg={inputMsg}
          isStreaming={isStreaming}
          textareaRef={textareaRef}
          onChange={setInputMsg}
          onKeyDown={handleKeyDown}
          onSend={executeSend}
        />
      </div>

      <AgentMemoryPanel
        profileFacts={profileFacts}
        personas={personas}
        onRefresh={loadSideData}
      />
    </div>
  );
};
