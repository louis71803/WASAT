import React, { useState } from "react";
import { Check, MessageSquare, MoreVertical, Pin, Plus, Search, X } from "lucide-react";
import type { ConversationSummary } from "@/api/agent";
import { ConversationItemMenu } from "@/components/agent/ConversationItemMenu";
import { SidebarMemorySearchResults } from "@/components/agent/SidebarMemorySearchResults";
import { useSidebarMemorySearch } from "@/components/agent/useSidebarMemorySearch";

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
  onTogglePin: (c: ConversationSummary) => void;
  onRenameConv: (c: ConversationSummary, title: string) => Promise<void>;
  onToggleArchive: (c: ConversationSummary) => void;
  onDeleteConv: (c: ConversationSummary) => void;
  onJumpToMessage?: (conversationId: number, messageId: number) => void;
  onJumpToDiary?: (diaryId: number) => void;
}

interface OpenMenuState {
  conv: ConversationSummary;
  x: number;
  y: number;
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
  onTogglePin,
  onRenameConv,
  onToggleArchive,
  onDeleteConv,
  onJumpToMessage,
  onJumpToDiary,
}) => {
  const [menu, setMenu] = useState<OpenMenuState | null>(null);
  const [renamingId, setRenamingId] = useState<number | null>(null);
  const [renameDraft, setRenameDraft] = useState("");
  const [renameBusy, setRenameBusy] = useState(false);
  const search = useSidebarMemorySearch();

  const commitRename = async (c: ConversationSummary) => {
    const trimmed = renameDraft.trim();
    if (!trimmed || trimmed === c.title) {
      setRenamingId(null);
      return;
    }
    setRenameBusy(true);
    try {
      await onRenameConv(c, trimmed);
      setRenamingId(null);
    } finally {
      setRenameBusy(false);
    }
  };

  return (
    <div data-tour-id="agent-left-sidebar" className="w-64 shrink-0 wasat-pane rounded-2xl p-3 flex flex-col justify-between hidden md:flex">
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
          type="button"
          onClick={onNewChat}
          className="w-full py-2 px-3 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold text-xs flex items-center justify-center gap-1.5 shadow-sm mb-3 transition-colors"
        >
          <Plus className="w-4 h-4" />
          <span>開啟新對話</span>
        </button>

        <div className="pb-2.5 mb-2 border-b border-[var(--wasat-border)]">
          <div className="relative">
            <Search className="w-3.5 h-3.5 absolute left-2.5 top-2 text-[var(--wasat-text-muted)]" />
            <input
              type="text"
              value={search.query}
              onChange={(e) => search.setQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && search.isActive) { e.preventDefault(); search.submitNow(); }
                else if (e.key === "Escape" && search.query) { e.preventDefault(); search.clear(); }
              }}
              placeholder="搜尋對話、日記或夥伴名稱..."
              className="w-full pl-8 pr-7 py-1.5 rounded-xl border border-[#E5DDD0] dark:border-[#3A342E] bg-[#F7F3EB] dark:bg-[#2A2622] text-xs text-[var(--wasat-text)] placeholder-[var(--wasat-text-muted)] focus:outline-none focus:border-[#D97757]"
            />
            {search.query && (
              <button
                type="button"
                onClick={search.clear}
                aria-label="清除搜尋"
                title="清除搜尋"
                className="absolute right-1.5 top-1.5 p-0.5 rounded-md text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] hover:bg-[var(--wasat-surface)] transition-colors"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            )}
          </div>
        </div>

        {search.isActive ? (
          <>
            <div className="flex items-center justify-between text-[11px] font-bold text-[var(--wasat-text-muted)] px-1 mb-2">
              <span>{search.searching ? "記憶檢索中" : `搜尋結果 (${search.hits.length})`}</span>
              <button
                type="button"
                onClick={search.clear}
                className="text-[10px] px-1.5 py-0.5 rounded-lg border border-[var(--wasat-border)] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] transition-colors"
              >
                返回會話
              </button>
            </div>
            <SidebarMemorySearchResults
              query={search.searchedQuery}
              searching={search.searching}
              hits={search.hits}
              onJumpToMessage={onJumpToMessage}
              onJumpToDiary={onJumpToDiary}
            />
          </>
        ) : (
        <>
        <div className="flex items-center justify-between text-[11px] font-bold text-[var(--wasat-text-muted)] px-1 mb-2">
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
            {showArchived ? "含封存" : "僅一般"}
          </button>
        </div>

        <div className="space-y-1 overflow-y-auto flex-1 pr-1">
          {conversations.length === 0 ? (
            <p className="text-[11px] text-[var(--wasat-text-muted)] text-center py-6">
              尚無歷史會話紀錄。
            </p>
          ) : (
            conversations.map((c) => {
              const isMenuOpen = menu?.conv.id === c.id;
              const isRenaming = renamingId === c.id;
              return (
                <div
                  key={c.id}
                  onClick={() => {
                    if (!isRenaming) onSelectConv(c.id);
                  }}
                  className={`group w-full text-left p-2 rounded-xl text-xs font-medium flex items-center justify-between gap-1 cursor-pointer transition-all ${
                    activeConvId === c.id
                      ? "bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D] border border-[#D97757]/25 dark:border-[#E88D6D]/30"
                      : "text-[var(--wasat-text-muted)] hover:bg-[var(--wasat-surface-muted)] border border-transparent"
                  } ${c.is_archived ? "opacity-60" : ""}`}
                >
                  {isRenaming ? (
                    <div
                      className="flex items-center gap-1 flex-1 min-w-0"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <input
                        type="text"
                        autoFocus
                        value={renameDraft}
                        disabled={renameBusy}
                        onChange={(e) => setRenameDraft(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter") void commitRename(c);
                          if (e.key === "Escape") setRenamingId(null);
                        }}
                        className="flex-1 min-w-0 px-2 py-0.5 text-xs rounded-lg border border-[#D97757]/55 bg-[var(--wasat-surface)] text-[var(--wasat-text)] focus:outline-none"
                      />
                      <button
                        type="button"
                        disabled={renameBusy}
                        onClick={() => void commitRename(c)}
                        aria-label="確認重新命名"
                        className="p-1 rounded-md text-[#4F8A6E] hover:bg-[var(--wasat-surface)]"
                      >
                        <Check className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        disabled={renameBusy}
                        onClick={() => setRenamingId(null)}
                        aria-label="取消重新命名"
                        className="p-1 rounded-md text-[var(--wasat-text-muted)] hover:bg-[var(--wasat-surface)]"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ) : (
                    <>
                      <div className="flex items-center gap-1.5 truncate flex-1 min-w-0">
                        <MessageSquare className="w-3.5 h-3.5 shrink-0" />
                        <span className="truncate">{c.title}</span>
                        {c.is_pinned && (
                          <Pin
                            className="w-3 h-3 text-[#D97757] dark:text-[#E88D6D] shrink-0"
                            aria-label="已釘選"
                          />
                        )}
                        {showPersonaBadges && c.persona_name && (
                          <span className="text-[9px] px-1.5 py-0.5 rounded-full bg-[#D97757]/[0.12] text-[#B8593B] dark:bg-[#E88D6D]/[0.16] dark:text-[#F0AD93] font-bold shrink-0">
                            {c.persona_name}
                          </span>
                        )}
                      </div>

                      <button
                        type="button"
                        aria-label={`開啟「${c.title}」選單`}
                        onClick={(e) => {
                          e.stopPropagation();
                          const rect = e.currentTarget.getBoundingClientRect();
                          setMenu({ conv: c, x: rect.right + 4, y: rect.top });
                        }}
                        className={`p-1 rounded-lg transition-opacity shrink-0 hover:bg-[var(--wasat-surface)] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] ${
                          isMenuOpen ? "opacity-100 bg-[var(--wasat-surface)]" : "opacity-35 group-hover:opacity-100"
                        }`}
                      >
                        <MoreVertical className="w-3.5 h-3.5" />
                      </button>
                    </>
                  )}
                </div>
              );
            })
          )}
        </div>
        </>
        )}
      </div>

      {menu && (
        <ConversationItemMenu
          x={menu.x}
          y={menu.y}
          isPinned={Boolean(menu.conv.is_pinned)}
          isArchived={Boolean(menu.conv.is_archived)}
          onTogglePin={() => onTogglePin(menu.conv)}
          onStartRename={() => {
            setRenamingId(menu.conv.id);
            setRenameDraft(menu.conv.title);
          }}
          onToggleArchive={() => onToggleArchive(menu.conv)}
          onDelete={() => onDeleteConv(menu.conv)}
          onClose={() => setMenu(null)}
        />
      )}
    </div>
  );
};
