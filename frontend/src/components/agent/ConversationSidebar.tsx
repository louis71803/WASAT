import React from "react";
import { Plus, MessageSquare, Archive, ArchiveRestore, Trash2 } from "lucide-react";
import type { ConversationSummary } from "@/api/agent";

interface Props {
  conversations: ConversationSummary[];
  activeConvId: number | null;
  showArchived: boolean;
  showPersonaBadges?: boolean;
  activeTab?: "chat" | "diary";
  onTabChange?: (tab: "chat" | "diary") => void;
  showDiaryTab?: boolean;
  onNewChat: () => void;
  onSelectConv: (id: number) => void;
  onToggleShowArchived: () => void;
  onToggleArchive: (e: React.MouseEvent, c: ConversationSummary) => void;
  onDeleteConv: (e: React.MouseEvent, c: ConversationSummary) => void;
}

export const ConversationSidebar: React.FC<Props> = ({
  conversations,
  activeConvId,
  showArchived,
  showPersonaBadges = false,
  activeTab = "chat",
  onTabChange,
  showDiaryTab = false,
  onNewChat,
  onSelectConv,
  onToggleShowArchived,
  onToggleArchive,
  onDeleteConv,
}) => {
  return (
    <div className="w-64 shrink-0 wasat-pane rounded-2xl p-3 flex flex-col justify-between hidden md:flex">
      <div className="flex flex-col h-full overflow-hidden">
        {showDiaryTab && onTabChange && (
          <div className="grid grid-cols-2 gap-1 p-1 bg-[var(--wasat-surface-muted)] rounded-xl mb-3 text-xs font-bold">
            <button
              type="button"
              onClick={() => onTabChange("chat")}
              className={`py-1.5 rounded-lg transition-all ${
                activeTab === "chat"
                  ? "bg-[var(--wasat-surface)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                  : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
              }`}
            >
              💬 對話
            </button>
            <button
              type="button"
              onClick={() => onTabChange("diary")}
              className={`py-1.5 rounded-lg transition-all ${
                activeTab === "diary"
                  ? "bg-[var(--wasat-surface)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                  : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
              }`}
            >
              📓 日記
            </button>
          </div>
        )}

        <button
          onClick={onNewChat}
          className="w-full py-2 px-3 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold text-xs flex items-center justify-center gap-1.5 shadow-sm mb-3 transition-colors"
        >
          <Plus className="w-4 h-4" />
          <span>開啟新對話</span>
        </button>

        <div className="flex items-center justify-between text-[11px] font-bold text-slate-400 px-1 mb-2">
          <span>歷史會話</span>
          <button
            type="button"
            onClick={onToggleShowArchived}
            className={`text-[10px] px-1.5 py-0.5 rounded-lg border transition-colors ${
              showArchived
                ? "bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D] border-[#D97757]/30 font-bold"
                : "text-[var(--wasat-text-muted)] border-[var(--wasat-border)] hover:text-[var(--wasat-text)]"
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
                onClick={() => onSelectConv(c.id)}
                className={`group w-full text-left p-2 rounded-xl text-xs font-medium flex items-center justify-between cursor-pointer transition-all ${
                  activeConvId === c.id
                    ? "bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D] border border-[#D97757]/25 dark:border-[#E88D6D]/30"
                    : "text-[var(--wasat-text-muted)] hover:bg-[var(--wasat-surface-muted)]"
                } ${c.is_archived ? "opacity-60" : ""}`}
              >
                <div className="flex items-center gap-1.5 truncate flex-1 pr-1">
                  <MessageSquare className="w-3.5 h-3.5 shrink-0" />
                  <span className="truncate">{c.title}</span>
                  {showPersonaBadges && c.persona_name && (
                    <span className="text-[9px] px-1.5 py-0.5 rounded-full bg-[#D97757]/12 text-[#B8593B] dark:bg-[#E88D6D]/16 dark:text-[#F0AD93] font-bold shrink-0">
                      {c.persona_name}
                    </span>
                  )}
                </div>

                <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                  <button
                    type="button"
                    title={c.is_archived ? "取消隱藏 (解除封存)" : "隱藏會話 (封存)"}
                    onClick={(e) => onToggleArchive(e, c)}
                    className="p-1 rounded-lg text-slate-400 hover:text-indigo-600 dark:hover:text-indigo-400 hover:bg-white dark:hover:bg-slate-700"
                  >
                    {c.is_archived ? <ArchiveRestore className="w-3 h-3" /> : <Archive className="w-3 h-3" />}
                  </button>
                  <button
                    type="button"
                    title="永久刪除會話 (保留 L1 記憶)"
                    onClick={(e) => onDeleteConv(e, c)}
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
  );
};
