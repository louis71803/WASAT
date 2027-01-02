import React, { useCallback, useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { BarChart3, BookOpen, Plus, Search, X } from "lucide-react";
import type { HabitResponse } from "@/api/habits";
import {
  habitEntriesApi,
  type HabitEntryResponse,
  type HabitEntryUpdate,
  type HabitGrowthStatsResponse,
} from "@/api/habitEntries";
import { HabitEntryItem } from "@/components/habits/HabitEntryItem";
import { HabitGrowthStats } from "@/components/habits/HabitGrowthStats";

interface HabitDetailModalProps {
  habit: HabitResponse | null;
  onClose: () => void;
  onOpenQuickLog: (habit: HabitResponse) => void;
  onChanged: () => Promise<void> | void;
}

export const HabitDetailModal: React.FC<HabitDetailModalProps> = ({
  habit,
  onClose,
  onOpenQuickLog,
  onChanged,
}) => {
  const [tab, setTab] = useState<"entries" | "stats">("entries");
  const [keyword, setKeyword] = useState("");
  const [entries, setEntries] = useState<HabitEntryResponse[]>([]);
  const [stats, setStats] = useState<HabitGrowthStatsResponse | null>(null);
  const [loading, setLoading] = useState(false);

  const loadEntries = useCallback(async (hid: number, kw: string) => {
    setLoading(true);
    try {
      setEntries(await habitEntriesApi.list(hid, { keyword: kw || undefined, limit: 80 }));
    } catch {
      setEntries([]);
    } finally {
      setLoading(false);
    }
  }, []);

  const loadStats = useCallback(async (hid: number) => {
    setLoading(true);
    try {
      setStats(await habitEntriesApi.getStats(hid, 8));
    } catch {
      setStats(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!habit || habit.id < 0) return;
    setTab("entries");
    setKeyword("");
    void loadEntries(habit.id, "");
  }, [habit, loadEntries]);

  useEffect(() => {
    if (!habit || habit.id < 0) return;
    if (tab === "stats") void loadStats(habit.id);
  }, [habit, tab, loadStats]);

  if (!habit || habit.id < 0 || typeof document === "undefined") return null;

  const handleUpdate = async (entryId: number, patch: HabitEntryUpdate) => {
    await habitEntriesApi.update(entryId, patch);
    await loadEntries(habit.id, keyword);
    await onChanged();
  };

  const handleDelete = async (entryId: number) => {
    await habitEntriesApi.remove(entryId);
    await loadEntries(habit.id, keyword);
    await onChanged();
  };

  return createPortal(
    <div
      role="dialog"
      aria-modal="true"
      aria-label={`${habit.name} 筆記與統計`}
      className="fixed inset-0 z-[60] flex items-center justify-center bg-black/45 backdrop-blur-sm p-4"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="w-full max-w-2xl rounded-3xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] shadow-2xl overflow-hidden flex flex-col max-h-[84vh]">
        <div className="flex flex-wrap items-center justify-between gap-2 px-5 py-4 border-b border-dashed border-[var(--wasat-border)]">
          <div className="flex items-center gap-2.5 min-w-0">
            <span className="text-xl">{habit.icon}</span>
            <div className="min-w-0">
              <h2 className="text-base font-extrabold text-[var(--wasat-text)] truncate">{habit.name}</h2>
              <p className="text-[11px] font-mono text-[var(--wasat-text-muted)]">
                {habit.total_target
                  ? `累計 ${habit.total_progress ?? 0} / ${habit.total_target} ${habit.unit} (${habit.progress_pct ?? 0}%)`
                  : `累計 ${habit.total_progress ?? 0} ${habit.unit} · 連續 ${habit.current_streak} ${habit.streak_unit === "week" ? "週" : "天"}`}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {!habit.archived && (
              <button
                type="button"
                onClick={() => {
                  onClose();
                  onOpenQuickLog(habit);
                }}
                className="flex items-center gap-1 px-3 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] text-white text-xs font-bold shadow-sm"
              >
                <Plus className="w-3.5 h-3.5" />
                <span>寫一筆紀錄</span>
              </button>
            )}
            <button
              type="button"
              onClick={onClose}
              className="p-1.5 rounded-xl text-[var(--wasat-text-muted)] hover:bg-[var(--wasat-surface-muted)]"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        <div className="flex items-center gap-1 px-5 pt-3 text-xs font-bold">
          {(
            [
              { key: "entries", label: "心得筆記流", Icon: BookOpen },
              { key: "stats", label: "成長統計", Icon: BarChart3 },
            ] as const
          ).map(({ key, label, Icon }) => (
            <button
              key={key}
              type="button"
              onClick={() => setTab(key)}
              className={`flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl transition ${
                tab === key
                  ? "bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D]"
                  : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              <span>{label}</span>
            </button>
          ))}
        </div>

        <div className="p-5 overflow-y-auto flex-1 space-y-3 text-xs">
          {tab === "entries" ? (
            <>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void loadEntries(habit.id, keyword);
                }}
                className="flex items-center gap-2"
              >
                <div className="relative flex-1">
                  <Search className="w-3.5 h-3.5 text-[var(--wasat-text-muted)] absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    type="text"
                    value={keyword}
                    onChange={(e) => setKeyword(e.target.value)}
                    placeholder="搜尋心得摘要、筆記內容或標籤…"
                    className="w-full pl-8 pr-3 py-2 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 text-[var(--wasat-text)] outline-none focus:border-[#D97757]"
                  />
                </div>
                <button
                  type="submit"
                  className="px-3.5 py-2 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:bg-[var(--wasat-surface-muted)] font-bold text-[var(--wasat-text)]"
                >
                  搜尋
                </button>
              </form>

              {loading ? (
                <div className="py-10 text-center text-[var(--wasat-text-muted)]">載入筆記中…</div>
              ) : entries.length === 0 ? (
                <div className="py-10 rounded-2xl border border-dashed border-[var(--wasat-border)] text-center text-[var(--wasat-text-muted)]">
                  尚無心得筆記紀錄；點右上角「寫一筆紀錄」或在聊天室告訴夥伴進度與心得即可自動歸檔！
                </div>
              ) : (
                <div className="space-y-2.5">
                  {entries.map((entry) => (
                    <HabitEntryItem
                      key={entry.id}
                      entry={entry}
                      unit={habit.unit}
                      onUpdate={handleUpdate}
                      onDelete={handleDelete}
                    />
                  ))}
                </div>
              )}
            </>
          ) : loading ? (
            <div className="py-10 text-center text-[var(--wasat-text-muted)]">計算成長統計中…</div>
          ) : stats ? (
            <HabitGrowthStats stats={stats} accentColor={habit.color} />
          ) : (
            <div className="py-10 text-center text-[var(--wasat-text-muted)]">無法載入成長統計資料</div>
          )}
        </div>
      </div>
    </div>,
    document.body
  );
};
