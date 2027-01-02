import React, { useEffect, useState } from "react";
import { BookOpen, Check, Flame, Plus, Save } from "lucide-react";
import type { WeeklyStatsBundle } from "@/api/weeklyReview";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";

interface WeeklyHighlightsSectionProps {
  stats: WeeklyStatsBundle;
  initialReflection: string;
  savingReflection: boolean;
  onSaveReflection: (text: string, createTodo: boolean) => Promise<void>;
}

export const WeeklyHighlightsSection: React.FC<WeeklyHighlightsSectionProps> = ({
  stats,
  initialReflection,
  savingReflection,
  onSaveReflection,
}) => {
  const [reflection, setReflection] = useState(initialReflection);
  const [savedFlag, setSavedFlag] = useState<string | null>(null);

  useEffect(() => {
    setReflection(initialReflection);
  }, [initialReflection]);

  const totalCompleted = stats.completed_schedules + stats.completed_todos;
  const focusHours = (stats.pomodoro_minutes / 60).toFixed(1);

  const handleSave = async (createTodo: boolean) => {
    setSavedFlag(null);
    await onSaveReflection(reflection, createTodo);
    setSavedFlag(createTodo ? "已儲存並加入下週待辦！" : "已儲存本週小記。");
  };

  return (
    <WarmInteractiveCard glowTone="sage" padding="md">
      <div className="space-y-4 text-xs">
        <div>
          <h2 className="text-sm font-extrabold text-[var(--wasat-text)]">
            ②-A 📚 本週生活與習慣成長精粹
          </h2>
          <p className="text-[11px] text-[var(--wasat-text-muted)] mt-0.5">
            彙整本週完成任務、專注時數、習慣打卡率與 `habit_entries` 讀書／訓練心得。
          </p>
        </div>

        <div className="grid grid-cols-3 gap-2.5">
          <div className="p-3 rounded-2xl bg-[var(--wasat-surface-muted)]/55 border border-[var(--wasat-border)]">
            <span className="text-[10px] text-[var(--wasat-text-muted)] block">本週完成任務</span>
            <span className="text-lg font-extrabold font-mono text-[#4F8A6E] dark:text-[#6EB08F]">
              {totalCompleted}
            </span>
          </div>
          <div className="p-3 rounded-2xl bg-[var(--wasat-surface-muted)]/55 border border-[var(--wasat-border)]">
            <span className="text-[10px] text-[var(--wasat-text-muted)] block">專注番茄鐘</span>
            <span className="text-lg font-extrabold font-mono text-[#D97757] dark:text-[#E88D6D]">
              {focusHours}h
            </span>
            <span className="text-[10px] text-[var(--wasat-text-muted)] ml-1">
              ({stats.pomodoro_sessions} 顆)
            </span>
          </div>
          <div className="p-3 rounded-2xl bg-[var(--wasat-surface-muted)]/55 border border-[var(--wasat-border)]">
            <span className="text-[10px] text-[var(--wasat-text-muted)] block">習慣筆記紀錄</span>
            <span className="text-lg font-extrabold font-mono text-[#D4954A] dark:text-[#E5AD61]">
              {stats.habit_entry_highlights.length}
            </span>
          </div>
        </div>

        {stats.habit_stats.length > 0 && (
          <div className="space-y-1.5">
            <div className="flex items-center gap-1 text-[11px] font-bold text-[var(--wasat-text-muted)]">
              <Flame className="w-3.5 h-3.5 text-[#D97757]" />
              <span>各習慣本週打卡達成率</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {stats.habit_stats.map((h) => (
                <div
                  key={h.habit_id}
                  className="p-2.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/85 space-y-1"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold truncate">
                      {h.icon} {h.name}
                    </span>
                    <span className="font-mono text-[11px] font-bold text-[#4F8A6E] dark:text-[#6EB08F]">
                      {h.week_checkins}/{h.week_target}天 ({h.completion_pct}%)
                    </span>
                  </div>
                  <div className="w-full h-1.5 rounded-full bg-[#EAE1D3] dark:bg-[#332D28] overflow-hidden">
                    <div
                      className="h-full rounded-full bg-[#4F8A6E] dark:bg-[#6EB08F]"
                      style={{ width: `${h.completion_pct}%` }}
                    />
                  </div>
                  {h.total_target ? (
                    <div className="text-[10px] font-mono text-[var(--wasat-text-muted)]">
                      本週 +{h.week_amount} {h.unit} · 總進度 {h.total_progress}/{h.total_target} {h.unit} ({h.progress_pct ?? 0}%)
                    </div>
                  ) : null}
                </div>
              ))}
            </div>
          </div>
        )}

        {stats.habit_entry_highlights.length > 0 && (
          <div className="space-y-1.5">
            <div className="flex items-center gap-1 text-[11px] font-bold text-[var(--wasat-text-muted)]">
              <BookOpen className="w-3.5 h-3.5 text-[#4F8A6E]" />
              <span>本週學習與訓練筆記精粹</span>
            </div>
            <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
              {stats.habit_entry_highlights.map((entry) => (
                <div
                  key={entry.entry_id}
                  className="p-2.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/85 hover:border-[#4F8A6E]/45 transition-colors space-y-0.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-1.5">
                    <span className="font-bold text-[var(--wasat-text)]">
                      {entry.habit_icon} {entry.habit_name} · +{entry.amount} {entry.unit}
                    </span>
                    <span className="text-[10px] font-mono text-[var(--wasat-text-muted)]">
                      {entry.log_date}
                      {entry.total_target
                        ? ` · 總進度 ${entry.total_progress}/${entry.total_target}`
                        : ""}
                    </span>
                  </div>
                  {entry.summary && (
                    <p className="text-[11px] font-semibold text-[#C46344] dark:text-[#E88D6D]">
                      {entry.summary}
                    </p>
                  )}
                  {entry.content_md && (
                    <p className="text-[11px] text-[var(--wasat-text-muted)] line-clamp-2">
                      {entry.content_md}
                    </p>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="pt-2 border-t border-dashed border-[var(--wasat-border)] space-y-2">
          <label className="block space-y-1">
            <span className="text-[11px] font-bold text-[var(--wasat-text)]">
              ✏️ 下週最想推進的小事（選填，重跑 AI 草稿絕不覆蓋）
            </span>
            <textarea
              rows={2}
              value={reflection}
              onChange={(e) => setReflection(e.target.value)}
              placeholder="例如：把《說理》第 5 章讀完並整理一頁筆記，或週三前完成論文初稿"
              className="w-full px-3 py-2 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 text-[var(--wasat-text)] outline-none focus:border-[#D97757] resize-none"
            />
          </label>
          <div className="flex flex-wrap items-center justify-between gap-2">
            {savedFlag ? (
              <span className="inline-flex items-center gap-1 text-[11px] font-bold text-[#4F8A6E] dark:text-[#6EB08F]">
                <Check className="w-3.5 h-3.5" />
                <span>{savedFlag}</span>
              </span>
            ) : (
              <span className="text-[10px] text-[var(--wasat-text-muted)]">
                寫完可直接一鍵排成下週一待辦（同步 Google Tasks）
              </span>
            )}
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                disabled={savingReflection}
                onClick={() => void handleSave(false)}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:border-[#4F8A6E] font-bold disabled:opacity-50"
              >
                <Save className="w-3.5 h-3.5" />
                <span>儲存小記</span>
              </button>
              <button
                type="button"
                disabled={savingReflection || !reflection.trim()}
                onClick={() => void handleSave(true)}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-[#4F8A6E] hover:bg-[#3F745B] text-white font-bold shadow-sm disabled:opacity-45"
              >
                <Plus className="w-3.5 h-3.5" />
                <span>轉成下週待辦</span>
              </button>
            </div>
          </div>
        </div>
      </div>
    </WarmInteractiveCard>
  );
};
