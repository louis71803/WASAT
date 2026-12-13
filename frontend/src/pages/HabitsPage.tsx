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
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-extrabold tracking-tight">習慣追蹤 & 熱力圖</h1>
            <span className="text-xs px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 font-bold border border-emerald-500/20">
              GitHub Contribution Heatmap
            </span>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
            依使用者時區精準記錄打卡、累積連續天數 (Streak)，打卡自動連動 Cubic 終端推播
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => loadData()}
            title="重新整理資料"
            className="p-2 rounded-xl border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-400 transition-colors"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
          </button>
          <button
            onClick={() => {
              setEditingHabit(null);
              setModalOpen(true);
            }}
            className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold shadow-sm transition-all"
          >
            <Plus className="w-4 h-4" />
            <span>新增習慣</span>
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
          <span className="text-[11px] text-slate-500 dark:text-slate-400 font-semibold">今日每日習慣完成率</span>
          <div className="flex items-baseline gap-1 mt-1">
            <span className="text-2xl font-extrabold font-mono text-emerald-600 dark:text-emerald-400">
              {stats.dailyRate}%
            </span>
            <span className="text-xs text-slate-400">
              ({stats.completedDaily}/{stats.totalDaily})
            </span>
          </div>
        </div>

        <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
          <span className="text-[11px] text-slate-500 dark:text-slate-400 font-semibold">本週彈性習慣達標</span>
          <div className="flex items-baseline gap-1 mt-1">
            <span className="text-2xl font-extrabold font-mono text-sky-600 dark:text-sky-400">
              {stats.completedWeekly} / {stats.totalWeekly}
            </span>
            <span className="text-xs text-slate-400">
              ({stats.weeklyRate}%)
            </span>
          </div>
        </div>

        <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
          <span className="text-[11px] text-slate-500 dark:text-slate-400 font-semibold">年度活躍天數</span>
          <div className="flex items-baseline gap-1 mt-1">
            <span className="text-2xl font-extrabold font-mono text-indigo-600 dark:text-indigo-400">
              {heatmap?.active_days ?? 0}
            </span>
            <span className="text-xs text-slate-400">天 / 365天</span>
          </div>
        </div>

        <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
          <span className="text-[11px] text-slate-500 dark:text-slate-400 font-semibold">最長連續紀錄</span>
          <div className="flex items-baseline gap-1 mt-1">
            <span className="text-2xl font-extrabold font-mono text-amber-500">
              {heatmap?.max_streak ?? 0}
            </span>
            <span className="text-xs text-slate-400">天</span>
          </div>
        </div>
      </div>

      <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div className="flex items-center gap-1.5 flex-wrap">
            <button
              onClick={() => setSelectedHabitId(null)}
              className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-all ${
                selectedHabitId === null
                  ? "bg-slate-900 text-white dark:bg-slate-100 dark:text-slate-900 shadow-sm"
                  : "bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 hover:bg-slate-200 dark:hover:bg-slate-700"
              }`}
            >
              全部習慣
            </button>
            {habits.map((h) => (
              <button
                key={h.id}
                onClick={() => setSelectedHabitId(h.id)}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold transition-all ${
                  selectedHabitId === h.id
                    ? "text-white shadow-sm"
                    : "bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 hover:bg-slate-200 dark:hover:bg-slate-700"
                }`}
                style={{ backgroundColor: selectedHabitId === h.id ? h.color : undefined }}
              >
                <span>{h.icon}</span>
                <span>{h.name}</span>
              </button>
            ))}
          </div>
          <span className="text-[11px] font-mono text-slate-400">
            {activeHabit ? `篩選檢視：${activeHabit.name}` : "檢視：全域 365 天總打卡"}
          </span>
        </div>

        <HabitHeatmap
          cells={heatmap?.cells ?? []}
          accentColor={activeHabit?.color ?? "#22C55E"}
        />
      </div>

      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-extrabold">追蹤中習慣 ({habits.length})</h2>
          <span className="text-xs text-slate-400">點擊按鈕直接快速打卡</span>
        </div>

        {habits.length === 0 ? (
          <div className="p-12 text-center rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
            <Sparkles className="w-8 h-8 text-indigo-500 mx-auto" />
            <p className="text-sm font-bold">目前尚未建立任何習慣</p>
            <p className="text-xs text-slate-400">
              點擊右上角「新增習慣」開始追蹤，或在對話中告訴助理「我剛完成健身」自動打卡！
            </p>
          </div>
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
