import React, { useState, useEffect, useCallback, useMemo } from "react";
import { Plus, Sparkles } from "lucide-react";
import { annualReviewApi } from "@/api/annualReview";
import { habitsApi, type HabitResponse, type HeatmapResponse, type HabitCreate } from "@/api/habits";
import { habitEntriesApi, type HabitEntryCreateResponse } from "@/api/habitEntries";
import { ArchivedHabitsShelf } from "@/components/habits/ArchivedHabitsShelf";
import { HabitHeatmap } from "@/components/habits/HabitHeatmap";
import { HabitFormModal } from "@/components/habits/HabitFormModal";
import { HabitCard } from "@/components/habits/HabitCard";
import { HabitStatsGrid } from "@/components/habits/HabitStatsGrid";
import { HabitQuickLogModal } from "@/components/habits/HabitQuickLogModal";
import { HabitDetailModal } from "@/components/habits/HabitDetailModal";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { useAvatarStore } from "@/stores/useAvatarStore";
import {
  mergeDemoHabits,
  mergeDemoHeatmap,
  useOnboardingDemoStore,
} from "@/stores/useOnboardingDemoStore";

export const HabitsMainTab: React.FC = () => {
  const [allHabits, setAllHabits] = useState<HabitResponse[]>([]);
  const [goalByHabitId, setGoalByHabitId] = useState<Record<number, string>>({});
  const [selectedHabitId, setSelectedHabitId] = useState<number | null>(null);
  const [heatmap, setHeatmap] = useState<HeatmapResponse | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingHabit, setEditingHabit] = useState<HabitResponse | null>(null);
  const [quickLogHabit, setQuickLogHabit] = useState<HabitResponse | null>(null);
  const [detailHabit, setDetailHabit] = useState<HabitResponse | null>(null);

  const demoActive = useOnboardingDemoStore((s) => s.active);
  const demoHabit = useOnboardingDemoStore((s) => s.demoHabit);
  const demoHeatmapDate = useOnboardingDemoStore((s) => s.demoHeatmapDate);
  const triggerDemoHabitCheckin = useOnboardingDemoStore((s) => s.triggerDemoHabitCheckin);

  const loadData = useCallback(async () => {
    try {
      const [hList, hm, goals] = await Promise.all([
        habitsApi.list(true),
        habitsApi.getHeatmap(365, selectedHabitId),
        annualReviewApi.listGoals().catch(() => []),
      ]);
      setAllHabits(hList);
      setHeatmap(hm);
      const map: Record<number, string> = {};
      for (const g of goals) {
        if (g.linked_habit_id !== null && !map[g.linked_habit_id]) {
          map[g.linked_habit_id] = g.title;
        }
      }
      setGoalByHabitId(map);
    } catch {
      // Graceful fallback
    }
  }, [selectedHabitId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  useEffect(() => {
    if (demoActive) return;
    const onVisible = () => {
      if (document.visibilityState === "visible") void loadData();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => document.removeEventListener("visibilitychange", onVisible);
  }, [demoActive, loadData]);

  const activeHabits = useMemo(() => allHabits.filter((h) => !h.archived), [allHabits]);
  const archivedHabits = useMemo(() => allHabits.filter((h) => h.archived), [allHabits]);

  const effectiveHabits = useMemo(
    () => (demoActive ? mergeDemoHabits(activeHabits, demoHabit) : activeHabits),
    [demoActive, activeHabits, demoHabit]
  );

  const effectiveHeatmap = useMemo(
    () => (demoActive ? mergeDemoHeatmap(heatmap, demoHabit, demoHeatmapDate) : heatmap),
    [demoActive, heatmap, demoHabit, demoHeatmapDate]
  );

  const activeHabit = useMemo(
    () => effectiveHabits.find((h) => h.id === selectedHabitId) ?? null,
    [effectiveHabits, selectedHabitId]
  );

  const stats = useMemo(() => {
    const dailyHabits = effectiveHabits.filter((h) => h.frequency_type !== "weekly");
    const weeklyHabits = effectiveHabits.filter((h) => h.frequency_type === "weekly");
    const totalDaily = dailyHabits.length;
    const completedDaily = dailyHabits.filter(
      (h) => h.today_checked_in ?? h.today_count >= h.target_per_day
    ).length;
    const dailyRate = totalDaily > 0 ? Math.round((completedDaily / totalDaily) * 100) : 0;
    const totalWeekly = weeklyHabits.length;
    const completedWeekly = weeklyHabits.filter(
      (h) => (h.week_count ?? 0) >= (h.target_per_week || 1)
    ).length;
    const weeklyRate = totalWeekly > 0 ? Math.round((completedWeekly / totalWeekly) * 100) : 0;
    return { totalDaily, completedDaily, dailyRate, totalWeekly, completedWeekly, weeklyRate };
  }, [effectiveHabits]);

  const triggerHabitCelebration = (targetHabit: HabitResponse | undefined, newStreak: number) => {
    const weeklyTarget = targetHabit?.target_per_week || 1;
    const prevWeekCount = targetHabit?.week_count ?? 0;
    const weeklyGoalJustMet =
      targetHabit?.frequency_type === "weekly" &&
      prevWeekCount < weeklyTarget &&
      prevWeekCount + 1 >= weeklyTarget;
    useAvatarStore.getState().triggerLifeEvent("habit", { streak: newStreak, weeklyGoalJustMet });
  };

  const handleQuickLog = async (habitId: number) => {
    if (habitId < 0) { triggerDemoHabitCheckin(); return; }
    try {
      const targetHabit = activeHabits.find((h) => h.id === habitId);
      const logRes = await habitsApi.logCheckin(habitId, { count: 1 });
      triggerHabitCelebration(targetHabit, logRes.current_streak);
      await loadData();
    } catch { /* ignore */ }
  };

  const handleRichEntryLogged = async (res: HabitEntryCreateResponse) => {
    triggerHabitCelebration(activeHabits.find((h) => h.id === res.habit.id), res.habit.current_streak);
    await loadData();
  };

  const handleArchiveCompleted = async (habitId: number) => {
    if (habitId < 0) return;
    try {
      await habitEntriesApi.archiveCompleted(habitId);
      if (selectedHabitId === habitId) setSelectedHabitId(null);
      await loadData();
    } catch { /* ignore */ }
  };

  const handleUndoLog = async (logId: number) => {
    if (logId < 0) return;
    try { await habitsApi.undoLog(logId); await loadData(); } catch { /* ignore */ }
  };

  const handleDeleteHabit = async (habitId: number) => {
    if (habitId < 0) return;
    try {
      await habitsApi.remove(habitId);
      if (selectedHabitId === habitId) setSelectedHabitId(null);
      await loadData();
    } catch { /* ignore */ }
  };

  const handleToggleArchive = async (habit: HabitResponse) => {
    if (habit.id < 0) return;
    try { await habitsApi.update(habit.id, { archived: !habit.archived }); await loadData(); } catch { /* ignore */ }
  };

  const handleModalSubmit = async (payload: HabitCreate) => {
    if (editingHabit) await habitsApi.update(editingHabit.id, payload);
    else await habitsApi.create(payload);
    await loadData();
  };

  return (
    <div className="space-y-5">
      <div className="flex justify-end">
        <button
          type="button"
          data-tour-id="habits-create-btn"
          onClick={() => { setEditingHabit(null); setModalOpen(true); }}
          className="flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white text-xs font-bold shadow-sm transition-all"
        >
          <Plus className="w-4 h-4" />
          <span>新增習慣</span>
        </button>
      </div>

      <HabitStatsGrid
        stats={stats}
        activeDays={effectiveHeatmap?.active_days ?? 0}
        maxStreak={effectiveHeatmap?.max_streak ?? 0}
      />

      <WarmInteractiveCard glowTone="sage" padding="md" mascotRail="habits-heatmap" dataTourId="habits-heatmap">
        <div className="space-y-4">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <div className="flex items-center gap-1.5 flex-wrap">
              <button
                type="button"
                onClick={() => setSelectedHabitId(null)}
                className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-all ${
                  selectedHabitId === null
                    ? "bg-[#2C2621] text-[#FFFDF9] dark:bg-[#F2ECE4] dark:text-[#211E1B] shadow-sm"
                    : "bg-[var(--wasat-surface-muted)] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
                }`}
              >
                全部習慣
              </button>
              {effectiveHabits.map((h) => (
                <button
                  type="button"
                  key={h.id}
                  onClick={() => setSelectedHabitId(h.id)}
                  className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold transition-all ${
                    selectedHabitId === h.id
                      ? "text-white shadow-sm"
                      : "bg-[var(--wasat-surface-muted)] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
                  }`}
                  style={{ backgroundColor: selectedHabitId === h.id ? h.color : undefined }}
                >
                  <span>{h.icon}</span>
                  <span>{h.name}</span>
                </button>
              ))}
            </div>
            <span className="text-[11px] font-mono text-[var(--wasat-text-muted)]">
              {activeHabit ? `篩選檢視：${activeHabit.name}` : "檢視：全域 365 天總打卡"}
            </span>
          </div>

          <HabitHeatmap cells={effectiveHeatmap?.cells ?? []} accentColor={activeHabit?.color ?? "#4F8A6E"} />
        </div>
      </WarmInteractiveCard>

      <div data-tour-id="habits-list" className="space-y-3">
        <div className="flex items-center justify-between px-1">
          <h2 className="text-base font-extrabold">追蹤中習慣 ({effectiveHabits.length})</h2>
          <span className="text-[11px] text-[var(--wasat-text-muted)]">點擊卡片檢視心得筆記與成長曲線</span>
        </div>

        {effectiveHabits.length === 0 ? (
          <WarmInteractiveCard glowTone="neutral" padding="md">
            <div className="py-8 text-center space-y-3">
              <Sparkles className="w-8 h-8 text-[#D97757] dark:text-[#E88D6D] mx-auto" />
              <p className="text-sm font-bold">目前尚未建立任何習慣</p>
              <p className="text-xs text-[var(--wasat-text-muted)]">
                點擊右上角「新增習慣」開始追蹤，或在對話中告訴助理進度與心得自動記錄！
              </p>
            </div>
          </WarmInteractiveCard>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {effectiveHabits.map((habit) => (
              <HabitCard
                key={habit.id}
                habit={habit}
                linkedGoalTitle={goalByHabitId[habit.id] ?? null}
                onQuickLog={handleQuickLog}
                onOpenQuickLog={(h) => { if (h.id >= 0) setQuickLogHabit(h); }}
                onOpenDetail={(h) => { if (h.id >= 0) setDetailHabit(h); }}
                onArchiveCompleted={handleArchiveCompleted}
                onUndoLog={handleUndoLog}
                onEdit={(h) => { if (h.id < 0) return; setEditingHabit(h); setModalOpen(true); }}
                onToggleArchive={handleToggleArchive}
                onDelete={handleDeleteHabit}
              />
            ))}
          </div>
        )}
      </div>

      <ArchivedHabitsShelf
        habits={archivedHabits}
        onOpenDetail={(h) => setDetailHabit(h)}
        onRestore={handleToggleArchive}
      />

      <HabitFormModal open={modalOpen} initialHabit={editingHabit} onClose={() => setModalOpen(false)} onSubmit={handleModalSubmit} />
      <HabitQuickLogModal habit={quickLogHabit} onClose={() => setQuickLogHabit(null)} onLogged={handleRichEntryLogged} />
      <HabitDetailModal habit={detailHabit} onClose={() => setDetailHabit(null)} onOpenQuickLog={(h) => setQuickLogHabit(h)} onChanged={loadData} />
    </div>
  );
};
