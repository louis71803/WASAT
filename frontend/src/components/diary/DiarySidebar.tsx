import React from "react";
import type { DiaryEntryResponse } from "@/api/diary";
import { stripMarkdownPreview } from "@/components/common/SimpleMarkdown";
import { Plus, Search, Calendar, Tag } from "lucide-react";

interface Props {
  entries: DiaryEntryResponse[];
  selectedId: number | null;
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
  onSelect,
  onNew,
  searchQuery,
  onSearchChange,
  selectedMonth,
  onMonthChange,
}) => {
  return (
    <div className="flex flex-col h-full bg-slate-50/70 dark:bg-slate-900/50 border-r border-slate-200 dark:border-slate-800">
      <div className="p-3 border-b border-slate-200 dark:border-slate-800 space-y-2.5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-1.5 font-bold text-xs">
            <Calendar className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
            <input
              type="month"
              value={selectedMonth}
              onChange={(e) => onMonthChange(e.target.value)}
              className="px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-[11px] font-mono focus:outline-none"
            />
          </div>
          <button
            type="button"
            onClick={onNew}
            className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white text-[11px] font-bold shadow-sm transition-colors"
          >
            <Plus className="w-3 h-3" />
            <span>寫日記</span>
          </button>
        </div>

        <div className="relative">
          <Search className="w-3.5 h-3.5 absolute left-2.5 top-2.5 text-slate-400" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="搜尋日記關鍵字..."
            className="w-full pl-8 pr-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs focus:outline-none focus:ring-1 focus:ring-indigo-500"
          />
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {entries.length === 0 ? (
          <div className="p-6 text-center text-xs text-slate-400">
            {searchQuery ? "找不到符合的日記" : "本月份尚無日記紀錄"}
          </div>
        ) : (
          entries.map((entry) => {
            const isSelected = entry.id === selectedId;
            const moodEmoji = MOOD_EMOJI[entry.mood] || "📝";
            return (
              <button
                key={entry.id}
                onClick={() => onSelect(entry)}
                className={`w-full text-left p-2.5 rounded-xl transition-all border ${
                  isSelected
                    ? "bg-[var(--wasat-accent-soft)] border-[#D97757]/30"
                    : "border-transparent hover:bg-[var(--wasat-surface)]/80"
                }`}
              >
                <div className="flex items-center justify-between text-[11px] text-slate-500 mb-1">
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
                <div className="font-bold text-xs text-slate-900 dark:text-slate-100 truncate">
                  {entry.title || "（未命名日記）"}
                </div>
                <div className="text-[11px] text-slate-400 line-clamp-2 mt-0.5 leading-relaxed">
                  {stripMarkdownPreview(entry.content)}
                </div>
                {entry.tags.length > 0 && (
                  <div className="flex items-center gap-1 mt-1.5 overflow-hidden">
                    <Tag className="w-2.5 h-2.5 text-slate-400 shrink-0" />
                    <span className="text-[10px] text-slate-500 truncate">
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
  );
};
