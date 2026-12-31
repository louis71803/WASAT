import React from "react";
import { Plus, Search, Tag, X } from "lucide-react";
import type { DiaryEntryResponse } from "@/api/diary";
import { stripMarkdownPreview } from "@/components/common/SimpleMarkdown";
import { WarmMonthPicker } from "@/components/common/WarmMonthPicker";

interface Props {
  entries: DiaryEntryResponse[];
  selectedId: number | null;
  activeTab?: "chat" | "diary";
  onTabChange?: (tab: "chat" | "diary") => void;
  showDiaryTab?: boolean;
  onSelect: (entry: DiaryEntryResponse | null) => void;
  onNew: () => void;
  searchQuery: string;
  onSearchChange: (q: string) => void;
  selectedMonth: string;
  onMonthChange: (m: string) => void;
}

const MOOD_EMOJI: Record<string, string> = {
  happy: "😊",
  calm: "🌿",
  excited: "🎉",
  tired: "🥱",
  sad: "😢",
  neutral: "😐",
};

export const DiarySidebar: React.FC<Props> = ({
  entries,
  selectedId,
  activeTab = "diary",
  onTabChange,
  showDiaryTab = false,
  onSelect,
  onNew,
  searchQuery,
  onSearchChange,
  selectedMonth,
  onMonthChange,
}) => (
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
        onClick={onNew}
        className="w-full py-2 px-3 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold text-xs flex items-center justify-center gap-1.5 shadow-sm mb-3 transition-colors"
      >
        <Plus className="w-4 h-4" />
        <span>寫日記</span>
      </button>

      <div className="space-y-2 pb-2.5 mb-2 border-b border-[var(--wasat-border)]">
        <WarmMonthPicker
          value={selectedMonth}
          onChange={onMonthChange}
          placeholder="全部月份"
          allowClear
          className="w-full"
        />
        <div className="relative">
          <Search className="w-3.5 h-3.5 absolute left-2.5 top-2 text-[var(--wasat-text-muted)]" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="搜尋日記關鍵字..."
            className="w-full pl-8 pr-7 py-1.5 rounded-xl border border-[#E5DDD0] dark:border-[#3A342E] bg-[#F7F3EB] dark:bg-[#2A2622] text-xs text-[var(--wasat-text)] placeholder-[var(--wasat-text-muted)] focus:outline-none focus:border-[#D97757]"
          />
          {searchQuery && (
            <button
              type="button"
              onClick={() => onSearchChange("")}
              aria-label="清除搜尋"
              title="清除搜尋"
              className="absolute right-1.5 top-1.5 p-0.5 rounded-md text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] hover:bg-[var(--wasat-surface)] transition-colors"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto space-y-1.5 pr-1">
        {entries.length === 0 ? (
          <div className="p-6 text-center text-[11px] text-[var(--wasat-text-muted)]">
            {searchQuery ? "找不到符合的日記" : selectedMonth ? "本月份尚無日記紀錄" : "尚無日記紀錄"}
          </div>
        ) : (
          entries.map((entry) => {
            const isSelected = entry.id === selectedId;
            const moodEmoji = MOOD_EMOJI[entry.mood] || "📝";
            return (
              <button
                key={entry.id}
                type="button"
                onClick={() => onSelect(entry)}
                className={`w-full text-left p-2.5 rounded-xl transition-all border ${
                  isSelected
                    ? "bg-[var(--wasat-accent-soft)] border-[#D97757]/30"
                    : "border-transparent hover:bg-[var(--wasat-surface-muted)]"
                }`}
              >
                <div className="flex items-center justify-between text-[11px] text-[var(--wasat-text-muted)] mb-1">
                  <div className="flex items-center gap-1.5">
                    <span className="font-mono">{entry.entry_date}</span>
                    {entry.source === "auto_digest" && (
                      <span className="px-1.5 py-0.5 rounded-full text-[9px] font-bold bg-amber-100/80 dark:bg-amber-900/40 text-amber-700 dark:text-amber-300">
                        ✨ 自動日誌
                      </span>
                    )}
                  </div>
                  <span title={entry.mood}>{moodEmoji}</span>
                </div>
                <div className="font-bold text-xs text-[var(--wasat-text)] truncate">
                  {entry.title || "（未命名日記）"}
                </div>
                <div className="text-[11px] text-[var(--wasat-text-muted)] line-clamp-2 mt-0.5 leading-relaxed">
                  {stripMarkdownPreview(entry.content)}
                </div>
                {entry.tags.length > 0 && (
                  <div className="flex items-center gap-1 mt-1.5 overflow-hidden">
                    <Tag className="w-2.5 h-2.5 text-[var(--wasat-text-muted)] shrink-0" />
                    <span className="text-[10px] text-[var(--wasat-text-muted)] truncate">
                      {entry.tags.join(", ")}
                    </span>
                  </div>
                )}
              </button>
            );
          })
        )}
      </div>
    </div>
  </div>
);
