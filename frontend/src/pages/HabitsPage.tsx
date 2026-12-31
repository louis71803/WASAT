import React, { useState, useEffect, useCallback, useMemo } from "react";
import {
  habitsApi,
  type HabitResponse,
  type HeatmapResponse,
  type HabitCreate,
} from "@/api/habits";
import { HabitHeatmap } from "@/components/habits/HabitHeatmap";
import { HabitFormModal } from "@/components/habits/HabitFormModal";
import { HabitCard } from "@/components/habits/HabitCard";
import { HabitStatsGrid } from "@/components/habits/HabitStatsGrid";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { useAvatarStore } from "@/stores/useAvatarStore";
import {
  mergeDemoHabits,
  mergeDemoHeatmap,
  useOnboardingDemoStore,
} from "@/stores/useOnboardingDemoStore";
import { Plus, Sparkles } from "lucide-react";

export const HabitsPage: React.FC = () => {
  const [habits, setHabits] = useState<HabitResponse[]>([]);
  const [selectedHabitId, setSelectedHabitId] = useState<number | null>(null);
  const [heatmap, setHeatmap] = useState<HeatmapResponse | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingHabit, setEditingHabit] = useState<HabitResponse | null>(null);
  const demoActive = useOnboardingDemoStore((s) => s.active);
  const demoHabit = useOnboardingDemoStore((s) => s.demoHabit);
  const demoHeatmapDate = useOnboardingDemoStore((s) => s.demoHeatmapDate);
  const triggerDemoHabitCheckin = useOnboardingDemoStore((s) => s.triggerDemoHabitCheckin);

  const loadData = useCallback(async () => {
    try {
      const [hList, hm] = await Promise.all([
        habitsApi.list(false),
        habitsApi.getHeatmap(365, selectedHabitId),
      ]);
      setHabits(hList);
      setHeatmap(hm);
    } catch {
      // Graceful fallback
    }
  }, [selectedHabitId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const effectiveHabits = useMemo(
    () => (demoActive ? mergeDemoHabits(habits, demoHabit) : habits),
    [demoActive, habits, demoHabit]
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
    const completedDaily = dailyHabits.filter((h) => h.today_count >= h.target_per_day).length;
    const dailyRate = totalDaily > 0 ? Math.round((completedDaily / totalDaily) * 100) : 0;

    const totalWeekly = weeklyHabits.length;
    const completedWeekly = weeklyHabits.filter((h) => (h.week_count ?? 0) >= (h.target_per_week || 1)).length;
    const weeklyRate = totalWeekly > 0 ? Math.round((completedWeekly / totalWeekly) * 100) : 0;

    return { totalDaily, completedDaily, dailyRate, totalWeekly, completedWeekly, weeklyRate };
  }, [effectiveHabits]);

  const handleQuickLog = async (habitId: number) => {
    if (habitId < 0) {
      triggerDemoHabitCheckin();
      return;
    }
    try {
      const targetHabit = habits.find((h) => h.id === habitId);
      const logRes = await habitsApi.logCheckin(habitId, { count: 1 });
      const weeklyTarget = targetHabit?.target_per_week || 1;
      const prevWeekCount = targetHabit?.week_count ?? 0;
      const weeklyGoalJustMet =
        targetHabit?.frequency_type === "weekly" &&
        prevWeekCount < weeklyTarget &&
        prevWeekCount + 1 >= weeklyTarget;
      useAvatarStore.getState().triggerLifeEvent("habit", {
        streak: logRes.current_streak,
        weeklyGoalJustMet,
      });
      await loadData();
    } catch {
      // Ignore
    }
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
    <div className="max-w-[1440px] mx-auto space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-4 px-1">
        <div>
          <h1 className="text-xl md:text-2xl font-bold tracking-tight text-[var(--wasat-text)]">
            習慣追蹤 & 熱力圖
          </h1>
          <p className="text-xs text-[var(--wasat-text-muted)] mt-0.5">
            依使用者時區精準記錄打卡、累積連續天數 (Streak)，打卡自動連動 Cubic 終端推播
          </p>
        </div>
        <div className="flex items-center gap-2">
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
      </header>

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

        <HabitHeatmap
          cells={effectiveHeatmap?.cells ?? []}
          accentColor={activeHabit?.color ?? "#4F8A6E"}
        />
        </div>
      </WarmInteractiveCard>

      <div data-tour-id="habits-list" className="space-y-3">
        <div className="flex items-center justify-between px-1">
          <h2 className="text-base font-extrabold">追蹤中習慣 ({effectiveHabits.length})</h2>
        </div>

        {effectiveHabits.length === 0 ? (
          <WarmInteractiveCard glowTone="neutral" padding="md">
            <div className="py-8 text-center space-y-3">
              <Sparkles className="w-8 h-8 text-[#D97757] dark:text-[#E88D6D] mx-auto" />
              <p className="text-sm font-bold">目前尚未建立任何習慣</p>
              <p className="text-xs text-[var(--wasat-text-muted)]">
                點擊右上角「新增習慣」開始追蹤，或在對話中告訴助理「我剛完成健身」自動打卡！
              </p>
            </div>
          </WarmInteractiveCard>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {effectiveHabits.map((habit) => (
              <HabitCard
                key={habit.id}
                habit={habit}
                onQuickLog={handleQuickLog}
                onUndoLog={handleUndoLog}
                onEdit={(h) => { if (h.id < 0) return; setEditingHabit(h); setModalOpen(true); }}
                onToggleArchive={handleToggleArchive}
                onDelete={handleDeleteHabit}
              />
            ))}
          </div>
        )}
      </div>

      <HabitFormModal
        open={modalOpen}
        initialHabit={editingHabit}
        onClose={() => setModalOpen(false)}
        onSubmit={handleModalSubmit}
      />
    </div>
  );
};
