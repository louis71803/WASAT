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
import { MessageSquare, Plus, Send, User, Bot, Wrench } from "lucide-react";

export const AgentPage: React.FC = () => {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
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

  const loadConversations = async () => {
    const list = await agentApi.getConversations().catch(() => []);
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

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputMsg.trim() || isStreaming) return;

    const message = inputMsg.trim();
    setInputMsg("");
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
        },
        onError: (err) => {
          setIsStreaming(false);
          setStreamingDelta(`[通訊異常: ${err.message}]`);
        },
      }
    );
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
      <div className="w-56 shrink-0 bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-3 flex flex-col justify-between hidden md:flex">
        <div>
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
          <div className="text-[11px] font-bold text-slate-400 px-1 mb-2">歷史會話</div>
          <div className="space-y-1 overflow-y-auto max-h-[calc(100vh-14rem)] pr-1">
            {conversations.map((c) => (
              <button
                key={c.id}
                onClick={() => setActiveConvId(c.id)}
                className={`w-full text-left p-2 rounded-xl text-xs font-medium truncate flex items-center gap-2 ${
                  activeConvId === c.id
                    ? "bg-indigo-50 dark:bg-indigo-950/70 text-indigo-600 dark:text-indigo-400 border border-indigo-200 dark:border-indigo-800"
                    : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
                }`}
              >
                <MessageSquare className="w-3.5 h-3.5 shrink-0" />
                <span className="truncate">{c.title}</span>
              </button>
            ))}
          </div>
        </div>
      </div>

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

        <form
          onSubmit={handleSendMessage}
          className="p-3 border-t border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/50 flex gap-2"
        >
          <input
            type="text"
            placeholder="請指示記帳、查詢或排程（例：幫我記一筆午餐 15.5 歐元）..."
            value={inputMsg}
            onChange={(e) => setInputMsg(e.target.value)}
            disabled={isStreaming}
            className="flex-1 px-4 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
          />
          <button
            type="submit"
            disabled={isStreaming || !inputMsg.trim()}
            className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-xs flex items-center gap-1.5 disabled:opacity-50"
          >
            <Send className="w-3.5 h-3.5" />
            <span>發送</span>
          </button>
        </form>
      </div>

      <AgentMemoryPanel
        profileFacts={profileFacts}
        personas={personas}
        onRefresh={loadSideData}
      />
    </div>
  );
};
