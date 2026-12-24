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
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { useAvatarStore } from "@/stores/useAvatarStore";
import { Plus, RefreshCw, Sparkles } from "lucide-react";

export const HabitsPage: React.FC = () => {
  const [habits, setHabits] = useState<HabitResponse[]>([]);
  const [selectedHabitId, setSelectedHabitId] = useState<number | null>(null);
  const [heatmap, setHeatmap] = useState<HeatmapResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingHabit, setEditingHabit] = useState<HabitResponse | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [hList, hm] = await Promise.all([
        habitsApi.list(false),
        habitsApi.getHeatmap(365, selectedHabitId),
      ]);
      setHabits(hList);
      setHeatmap(hm);
    } catch {
      // Graceful fallback
    } finally {
      setLoading(false);
    }
  }, [selectedHabitId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const activeHabit = useMemo(
    () => habits.find((h) => h.id === selectedHabitId) ?? null,
    [habits, selectedHabitId]
  );

  const stats = useMemo(() => {
    const dailyHabits = habits.filter((h) => h.frequency_type !== "weekly");
    const weeklyHabits = habits.filter((h) => h.frequency_type === "weekly");

    const totalDaily = dailyHabits.length;
    const completedDaily = dailyHabits.filter((h) => h.today_count >= h.target_per_day).length;
    const dailyRate = totalDaily > 0 ? Math.round((completedDaily / totalDaily) * 100) : 0;

    const totalWeekly = weeklyHabits.length;
    const completedWeekly = weeklyHabits.filter((h) => (h.week_count ?? 0) >= (h.target_per_week || 1)).length;
    const weeklyRate = totalWeekly > 0 ? Math.round((completedWeekly / totalWeekly) * 100) : 0;

    return { totalDaily, completedDaily, dailyRate, totalWeekly, completedWeekly, weeklyRate };
  }, [habits]);

  const handleQuickLog = async (habitId: number) => {
    try {
      await habitsApi.logCheckin(habitId, { count: 1 });
      useAvatarStore.getState().triggerTransientMood("happy", 3600);
      await loadData();
    } catch {
      // Ignore
    }
  };

  const handleUndoLog = async (logId: number) => {
    try {
      await habitsApi.undoLog(logId);
      await loadData();
    } catch {
      // Ignore
    }
  };

  const handleDeleteHabit = async (habitId: number) => {
    if (!window.confirm("確定要刪除此習慣及其所有歷史打卡紀錄嗎？")) return;
    try {
      await habitsApi.remove(habitId);
      if (selectedHabitId === habitId) setSelectedHabitId(null);
      await loadData();
    } catch {
      // Ignore
    }
  };

  const handleToggleArchive = async (habit: HabitResponse) => {
    try {
      await habitsApi.update(habit.id, { archived: !habit.archived });
      await loadData();
    } catch {
      // Ignore
    }
  };

  const handleModalSubmit = async (payload: HabitCreate) => {
    if (editingHabit) {
      await habitsApi.update(editingHabit.id, payload);
    } else {
      await habitsApi.create(payload);
    }
    await loadData();
  };

  return (
    <div className="max-w-[1440px] mx-auto space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-4 px-1">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <h1 className="text-xl md:text-2xl font-bold tracking-tight text-[var(--wasat-text)]">
              習慣追蹤 & 熱力圖
            </h1>
            <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F] font-bold border border-[#4F8A6E]/25">
              GitHub Contribution Heatmap
            </span>
          </div>
          <p className="text-xs text-[var(--wasat-text-muted)] mt-0.5">
            依使用者時區精準記錄打卡、累積連續天數 (Streak)，打卡自動連動 Cubic 終端推播
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => loadData()}
            title="重新整理資料"
            className="p-2 rounded-full bg-[#FFFDF9]/85 dark:bg-[#211E1B]/85 backdrop-blur-md border border-dashed border-[#DFD4C4] dark:border-[#3A342E] hover:border-[#D97757]/55 text-[var(--wasat-text-muted)] hover:text-[#D97757] transition-colors shadow-sm"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
          </button>
          <button
            type="button"
            onClick={() => {
              setEditingHabit(null);
              setModalOpen(true);
            }}
            className="flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white text-xs font-bold shadow-sm transition-all"
          >
            <Plus className="w-4 h-4" />
            <span>新增習慣</span>
          </button>
        </div>
      </header>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <WarmInteractiveCard glowTone="sage" padding="md">
          <span className="text-[11px] text-[var(--wasat-text-muted)] font-semibold">今日每日習慣完成率</span>
          <div className="flex items-baseline gap-1 mt-1">
            <span className="text-2xl font-extrabold font-mono text-[#4F8A6E] dark:text-[#6EB08F]">
              {stats.dailyRate}%
            </span>
            <span className="text-xs text-[var(--wasat-text-muted)]">
              ({stats.completedDaily}/{stats.totalDaily})
            </span>
          </div>
        </WarmInteractiveCard>

        <WarmInteractiveCard glowTone="neutral" padding="md">
          <span className="text-[11px] text-[var(--wasat-text-muted)] font-semibold">本週彈性習慣達標</span>
          <div className="flex items-baseline gap-1 mt-1">
            <span className="text-2xl font-extrabold font-mono text-[var(--wasat-text)]">
              {stats.completedWeekly} / {stats.totalWeekly}
            </span>
            <span className="text-xs text-[var(--wasat-text-muted)]">
              ({stats.weeklyRate}%)
            </span>
          </div>
        </WarmInteractiveCard>

        <WarmInteractiveCard glowTone="terracotta" padding="md">
          <span className="text-[11px] text-[var(--wasat-text-muted)] font-semibold">年度活躍天數</span>
          <div className="flex items-baseline gap-1 mt-1">
            <span className="text-2xl font-extrabold font-mono text-[#D97757] dark:text-[#E88D6D]">
              {heatmap?.active_days ?? 0}
            </span>
            <span className="text-xs text-[var(--wasat-text-muted)]">天 / 365天</span>
          </div>
        </WarmInteractiveCard>

        <WarmInteractiveCard glowTone="amber" padding="md">
          <span className="text-[11px] text-[var(--wasat-text-muted)] font-semibold">最長連續紀錄</span>
          <div className="flex items-baseline gap-1 mt-1">
            <span className="text-2xl font-extrabold font-mono text-amber-600 dark:text-amber-400">
              {heatmap?.max_streak ?? 0}
            </span>
            <span className="text-xs text-[var(--wasat-text-muted)]">天</span>
          </div>
        </WarmInteractiveCard>
      </div>

      <WarmInteractiveCard glowTone="sage" padding="md">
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
            {habits.map((h) => (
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
          cells={heatmap?.cells ?? []}
          accentColor={activeHabit?.color ?? "#4F8A6E"}
        />
        </div>
      </WarmInteractiveCard>

      <div className="space-y-3">
        <div className="flex items-center justify-between px-1">
          <h2 className="text-base font-extrabold">追蹤中習慣 ({habits.length})</h2>
          <span className="text-xs text-[var(--wasat-text-muted)]">點擊按鈕直接快速打卡</span>
        </div>

        {habits.length === 0 ? (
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
            {habits.map((habit) => (
              <HabitCard
                key={habit.id}
                habit={habit}
                onQuickLog={handleQuickLog}
                onUndoLog={handleUndoLog}
                onEdit={(h) => {
                  setEditingHabit(h);
                  setModalOpen(true);
                }}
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
