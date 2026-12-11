import React, { useState, useEffect, useRef } from "react";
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
import {
  MessageSquare,
  Plus,
  Send,
  User,
  Bot,
  Wrench,
  Archive,
  ArchiveRestore,
  Trash2,
} from "lucide-react";

export const AgentPage: React.FC = () => {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [showArchived, setShowArchived] = useState(false);
  const [activeConvId, setActiveConvId] = useState<number | null>(null);
  const [activeConv, setActiveConv] = useState<ConversationDetailResponse | null>(null);
  const [inputMsg, setInputMsg] = useState("");
  const [streamingDelta, setStreamingDelta] = useState("");
  const [liveTools, setLiveTools] = useState<ToolExecutionCard[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);

  const [pendingDrafts, setPendingDrafts] = useState<TransactionDraftResponse[]>([]);
  const [financeOpts, setFinanceOpts] = useState<FinanceOptionsResponse | null>(null);
  const [profileFacts, setProfileFacts] = useState<ProfileFactResponse[]>([]);
  const [personas, setPersonas] = useState<PersonaResponse[]>([]);

  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  const loadConversations = async (includeArch = showArchived) => {
    const list = await agentApi.getConversations(includeArch).catch(() => []);
    setConversations(list);
    if (list.length > 0 && activeConvId === null) {
      setActiveConvId(list[0].id);
    }
  };

  const loadDraftsAndOptions = async () => {
    const [drafts, opts] = await Promise.all([
      financeApi.listDrafts("pending").catch(() => []),
      financeApi.getOptions().catch(() => null),
    ]);
    setPendingDrafts(drafts);
    if (opts) setFinanceOpts(opts);
  };

  const loadSideData = async () => {
    const [facts, personList] = await Promise.all([
      agentApi.getMemoryProfile().catch(() => []),
      agentApi.getPersonas().catch(() => []),
    ]);
    setProfileFacts(facts);
    setPersonas(personList);
  };

  useEffect(() => {
    loadConversations();
    loadDraftsAndOptions();
    loadSideData();
  }, []);

  useEffect(() => {
    if (activeConvId !== null) {
      agentApi.getConversationDetail(activeConvId).then(setActiveConv).catch(console.error);
    }
  }, [activeConvId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [activeConv?.messages, streamingDelta, liveTools, pendingDrafts]);

  // Auto-resize textarea height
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
    const confirmed = window.confirm(
      `確定要永久刪除「${c.title}」對話紀錄嗎？\n\n（安心提醒：已學習的 L1 用戶記憶畫像將 100% 完整保留！）`
    );
    if (!confirmed) return;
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
    setIsStreaming(true);
    setStreamingDelta("");
    setLiveTools([]);

    let targetConvId = activeConvId;

    await agentApi.streamChat(
      {
        message,
        conversation_id: activeConvId || undefined,
        channel: "web",
      },
      {
        onMeta: (data) => {
          targetConvId = data.conversation_id;
          setActiveConvId(data.conversation_id);
          loadConversations();
        },
        onDelta: (delta) => {
          setStreamingDelta((prev) => prev + delta);
        },
        onToolCall: (tc) => {
          setLiveTools((prev) => [
            ...prev,
            { tool_name: tc.tool_name, arguments: tc.arguments, result: null },
          ]);
        },
        onToolResult: (tr) => {
          setLiveTools((prev) =>
            prev.map((item) =>
              item.tool_name === tr.tool_name && item.result === null
                ? { ...item, result: tr.result }
                : item
            )
          );
        },
        onDraft: (draft) => {
          setPendingDrafts((prev) => [draft, ...prev.filter((d) => d.id !== draft.id)]);
        },
        onDone: () => {
          setIsStreaming(false);
          setStreamingDelta("");
          if (targetConvId) {
            agentApi.getConversationDetail(targetConvId).then(setActiveConv);
          }
          loadDraftsAndOptions();
          loadSideData();
        },
        onError: (err) => {
          setIsStreaming(false);
          setStreamingDelta(`[通訊異常: ${err.message}]`);
        },
      }
    );
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    // Avoid triggering during CJK input composition (IME)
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
      {/* Conversations Sidebar */}
      <div className="w-64 shrink-0 bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-3 flex flex-col justify-between hidden md:flex">
        <div className="flex flex-col h-full overflow-hidden">
          <button
            onClick={() => {
              setActiveConvId(null);
              setActiveConv(null);
              setLiveTools([]);
            }}
            className="w-full py-2 px-3 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-xs flex items-center justify-center gap-1.5 shadow-sm mb-3"
          >
            <Plus className="w-4 h-4" />
            <span>開啟新對話</span>
          </button>

          <div className="flex items-center justify-between text-[11px] font-bold text-slate-400 px-1 mb-2">
            <span>歷史會話</span>
            <button
              type="button"
              onClick={() => {
                const next = !showArchived;
                setShowArchived(next);
                loadConversations(next);
              }}
              className={`text-[10px] px-1.5 py-0.5 rounded-lg border transition-colors ${
                showArchived
                  ? "bg-indigo-50 text-indigo-600 border-indigo-200 dark:bg-indigo-950 dark:text-indigo-400 dark:border-indigo-800 font-bold"
                  : "text-slate-400 border-slate-200 dark:border-slate-700 hover:text-slate-600"
              }`}
            >
              {showArchived ? "含隱藏" : "僅一般"}
            </button>
          </div>

          <div className="space-y-1 overflow-y-auto flex-1 pr-1">
            {conversations.length === 0 ? (
              <p className="text-[11px] text-slate-400 text-center py-6">尚無歷史會話紀錄。</p>
            ) : (
              conversations.map((c) => (
                <div
                  key={c.id}
                  onClick={() => setActiveConvId(c.id)}
                  className={`group w-full text-left p-2 rounded-xl text-xs font-medium flex items-center justify-between cursor-pointer transition-all ${
                    activeConvId === c.id
                      ? "bg-indigo-50 dark:bg-indigo-950/70 text-indigo-600 dark:text-indigo-400 border border-indigo-200 dark:border-indigo-800"
                      : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
                  } ${c.is_archived ? "opacity-60" : ""}`}
                >
                  <div className="flex items-center gap-2 truncate flex-1 pr-1">
                    <MessageSquare className="w-3.5 h-3.5 shrink-0" />
                    <span className="truncate">{c.title}</span>
                  </div>

                  <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                    <button
                      type="button"
                      title={c.is_archived ? "取消隱藏 (解除封存)" : "隱藏會話 (封存)"}
                      onClick={(e) => handleToggleArchive(e, c)}
                      className="p-1 rounded-lg text-slate-400 hover:text-indigo-600 dark:hover:text-indigo-400 hover:bg-white dark:hover:bg-slate-700"
                    >
                      {c.is_archived ? <ArchiveRestore className="w-3 h-3" /> : <Archive className="w-3 h-3" />}
                    </button>
                    <button
                      type="button"
                      title="永久刪除會話 (保留 L1 記憶)"
                      onClick={(e) => handleDeleteConversation(e, c)}
                      className="p-1 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-white dark:hover:bg-slate-700"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Main Chat Area */}
      <div className="flex-1 bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 flex flex-col overflow-hidden shadow-sm">
        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {(!activeConv?.messages || activeConv.messages.length === 0) && !streamingDelta && (
            <div className="h-full flex flex-col items-center justify-center text-center text-slate-400 p-8 space-y-2">
              <Bot className="w-10 h-10 text-indigo-400 opacity-60" />
              <p className="text-sm font-semibold text-slate-600 dark:text-slate-300">
                我是您的個人助理 W.A.S.A.T.
              </p>
              <p className="text-xs text-slate-400 max-w-sm">
                支援跨時區排程與多幣別記帳。記帳前會先產生待確認草稿卡片供您修改帳戶或幣別後入帳！
              </p>
            </div>
          )}

          {activeConv?.messages.map((m) => (
            <div
              key={m.id}
              className={`flex gap-3 ${m.role === "user" ? "justify-end" : "justify-start"}`}
            >
              {m.role !== "user" && (
                <div className="w-7 h-7 rounded-xl bg-indigo-600 text-white flex items-center justify-center shrink-0">
                  <Bot className="w-4 h-4" />
                </div>
              )}
              <div
                className={`max-w-[80%] rounded-2xl p-3.5 text-xs leading-relaxed whitespace-pre-wrap ${
                  m.role === "user"
                    ? "bg-indigo-600 text-white rounded-br-none"
                    : "bg-slate-100 dark:bg-slate-800 text-slate-900 dark:text-slate-100 rounded-bl-none border border-slate-200 dark:border-slate-700/60"
                }`}
              >
                {m.content}
              </div>
              {m.role === "user" && (
                <div className="w-7 h-7 rounded-xl bg-slate-200 dark:bg-slate-700 flex items-center justify-center shrink-0">
                  <User className="w-4 h-4" />
                </div>
              )}
            </div>
          ))}

          {liveTools.map((tc, idx) => (
            <div
              key={idx}
              className="bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-xl p-2.5 text-[11px] font-mono space-y-1"
            >
              <div className="flex items-center gap-1.5 text-indigo-600 dark:text-indigo-400 font-bold">
                <Wrench className="w-3.5 h-3.5" />
                <span>Tool: {tc.tool_name}</span>
              </div>
              <div className="text-slate-500 truncate">Args: {JSON.stringify(tc.arguments)}</div>
            </div>
          ))}

          {streamingDelta && (
            <div className="flex gap-3 justify-start">
              <div className="w-7 h-7 rounded-xl bg-indigo-600 text-white flex items-center justify-center shrink-0 animate-pulse">
                <Bot className="w-4 h-4" />
              </div>
              <div className="max-w-[80%] rounded-2xl p-3.5 text-xs leading-relaxed bg-slate-100 dark:bg-slate-800 rounded-bl-none border border-slate-200 dark:border-slate-700/60 whitespace-pre-wrap">
                {streamingDelta}
              </div>
            </div>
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

        {/* Input Bar with Auto-height textarea and shortcut tips */}
        <div className="p-3 border-t border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/50 flex flex-col gap-1.5">
          <div className="flex items-end gap-2">
            <textarea
              ref={textareaRef}
              rows={1}
              placeholder="請指示記帳、查詢或排程（例：幫我記一筆午餐 15.5 歐元）..."
              value={inputMsg}
              onChange={(e) => setInputMsg(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={isStreaming}
              className="flex-1 px-4 py-2.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500 resize-none max-h-36 leading-relaxed"
            />
            <button
              type="button"
              onClick={executeSend}
              disabled={isStreaming || !inputMsg.trim()}
              className="px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-xs flex items-center gap-1.5 disabled:opacity-50 shadow-sm shrink-0 h-10"
            >
              <Send className="w-3.5 h-3.5" />
              <span>發送</span>
            </button>
          </div>
          <div className="text-[10px] text-slate-400 px-1 font-medium">
            Enter 換行 · Ctrl + Enter 發送
          </div>
        </div>
      </div>

      {/* Right Side Memory & Persona Panel */}
      <AgentMemoryPanel
        profileFacts={profileFacts}
        personas={personas}
        onRefresh={loadSideData}
      />
    </div>
  );
};
