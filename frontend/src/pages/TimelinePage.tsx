import React, { useState, useEffect, useCallback } from "react";
import {
  schedulerApi,
  type TimelineResponse,
  type TimelineEventItem,
  type ScheduleItemResponse,
  type PomodoroStatusResponse,
} from "@/api/scheduler";
import { useCubicStore } from "@/stores/useCubicStore";
import { TimelineCharts } from "@/components/charts/TimelineCharts";
import { TimelineTodoList } from "@/components/scheduler/TimelineTodoList";
import { MonthlyReportView } from "@/components/reports/MonthlyReportView";
import {
  CalendarRange,
  Timer,
  Play,
  Pause,
  Square,
  BarChart3,
  Calendar,
} from "lucide-react";

export const TimelinePage: React.FC = () => {
  const [subTab, setSubTab] = useState<"timeline" | "reports">("timeline");
  const [view, setView] = useState<"day" | "week" | "month">("day");
  const [targetDate, setTargetDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [timeline, setTimeline] = useState<TimelineResponse | null>(null);
  const [todos, setTodos] = useState<ScheduleItemResponse[]>([]);
  const [pomo, setPomo] = useState<PomodoroStatusResponse | null>(null);
  const [pomoTitle, setPomoTitle] = useState("開發專注時段");
  const [loading, setLoading] = useState(true);

  const { state: cubicState, pomodoroPayload } = useCubicStore();

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [tRes, todoRes, pomoRes] = await Promise.all([
        schedulerApi.getTimeline(view, targetDate).catch(() => null),
        schedulerApi.listItems("todo", "pending").catch(() => []),
        schedulerApi.getCurrentPomodoro().catch(() => null),
      ]);
      if (tRes) setTimeline(tRes);
      setTodos(todoRes);
      if (pomoRes) setPomo(pomoRes);
    } finally {
      setLoading(false);
    }
  }, [view, targetDate]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    if (cubicState === "POMODORO" && pomodoroPayload) {
      setPomo((prev) => ({
        session_id: prev?.session_id ?? 1,
        task_title: pomodoroPayload.task_title,
        duration_sec: pomodoroPayload.total_sec,
        elapsed_sec: pomodoroPayload.total_sec - pomodoroPayload.remaining_sec,
        remaining_sec: pomodoroPayload.remaining_sec,
        progress_pct: pomodoroPayload.progress_pct,
        status: pomodoroPayload.status as PomodoroStatusResponse["status"],
        started_at: prev?.started_at ?? null,
        ended_at: prev?.ended_at ?? null,
      }));
    }
  }, [cubicState, pomodoroPayload]);

  useEffect(() => {
    if (pomo?.status !== "running") return;
    const interval = window.setInterval(() => {
      schedulerApi
        .getCurrentPomodoro()
        .then((res) => {
          setPomo(res);
          if (res.status === "completed") loadData();
        })
        .catch(() => null);
    }, 1000);
    return () => clearInterval(interval);
  }, [pomo?.status, loadData]);

  const handleAddTodo = async (title: string) => {
    await schedulerApi.createItem({ kind: "todo", title, category: "general" });
    setTodos(await schedulerApi.listItems("todo", "pending"));
  };

  const handleToggleTodo = async (id: number) => {
    await schedulerApi.updateItem(id, { status: "done" });
    setTodos((prev) => prev.filter((t) => t.id !== id));
    await loadData();
  };

  const formatEventMeta = (ev: TimelineEventItem) => {
    const timePart = ev.start_at && ev.start_at.length >= 16 ? ev.start_at.slice(11, 16) : "";
    if (ev.source_type === "todo") {
      return timePart && timePart !== "00:00" ? `${timePart} · 待辦` : "待辦";
    }
    if (ev.source_type === "reminder") {
      return timePart && timePart !== "00:00" ? `${timePart} · 提醒` : "提醒";
    }
    if (ev.is_all_day || ev.duration_min === 0) {
      return "全天";
    }
    return `${timePart || "全天"} · ${ev.duration_min} 分鐘`;
  };

  const formatPomoTime = (sec: number) => {
    const m = Math.floor(sec / 60).toString().padStart(2, "0");
    const s = (sec % 60).toString().padStart(2, "0");
    return `${m}:${s}`;
  };

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      {/* Subtab navigation */}
      <div className="flex items-center gap-1.5 p-1 bg-[var(--wasat-surface)] border border-[var(--wasat-border)] shadow-sm rounded-2xl w-fit text-xs font-bold">
        <button
          type="button"
          onClick={() => setSubTab("timeline")}
          className={`flex items-center gap-1.5 px-4 py-2 rounded-xl transition ${
            subTab === "timeline"
              ? "bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
              : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
          }`}
        >
          <Calendar className="w-3.5 h-3.5" />
          <span>時間線與番茄鐘</span>
        </button>
        <button
          type="button"
          onClick={() => setSubTab("reports")}
          className={`flex items-center gap-1.5 px-4 py-2 rounded-xl transition ${
            subTab === "reports"
              ? "bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
              : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
          }`}
        >
          <BarChart3 className="w-3.5 h-3.5" />
          <span>月度總結報表</span>
        </button>
      </div>

      {subTab === "reports" ? (
        <MonthlyReportView />
      ) : (
        <>
          <div className="flex flex-wrap items-center justify-between gap-4 bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm">
            <div>
              <h1 className="text-xl font-extrabold tracking-tight">時間線 & 專注統計</h1>
              <p className="text-xs text-slate-500">聚合日、週、月行程與番茄鐘專注紀錄，精確分析時間分配</p>
            </div>
            <div className="flex items-center gap-3">
              <input
                type="date"
                value={targetDate}
                onChange={(e) => setTargetDate(e.target.value)}
                className="px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
              />
              <div className="flex items-center gap-1 bg-[var(--wasat-surface-muted)] p-1 rounded-xl text-xs font-bold border border-[var(--wasat-border)]">
                {(["day", "week", "month"] as const).map((v) => (
                  <button
                    key={v}
                    onClick={() => setView(v)}
                    className={`px-3 py-1 rounded-lg uppercase ${
                      view === v ? "bg-[var(--wasat-surface)] text-[#D97757] dark:text-[#E88D6D] shadow-sm" : "text-[var(--wasat-text-muted)]"
                    }`}
                  >
                    {v}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 space-y-6">
              <div className="grid grid-cols-3 gap-4">
                <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm">
                  <span className="text-xs text-slate-500 font-medium block">總事件數</span>
                  <span className="text-2xl font-extrabold font-mono mt-1 block">{timeline?.total_events || 0}</span>
                </div>
                <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm">
                  <span className="text-xs text-slate-500 font-medium block">完成事件</span>
                  <span className="text-2xl font-extrabold font-mono text-emerald-600 mt-1 block">{timeline?.completed_events || 0}</span>
                </div>
                <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm">
                  <span className="text-xs text-slate-500 font-medium block">專注時數</span>
                  <span className="text-2xl font-extrabold font-mono text-[#D97757] dark:text-[#E88D6D] mt-1 block">
                    {((timeline?.total_focus_minutes || 0) / 60).toFixed(1)} h
                  </span>
                </div>
              </div>

              <TimelineCharts stats={timeline?.category_stats || []} />

              <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm space-y-3">
                <h2 className="text-sm font-bold flex items-center gap-2">
                  <CalendarRange className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" /> 日程事件時間軸
                </h2>
                {loading ? (
                  <div className="text-xs text-slate-400 py-6 text-center">載入中...</div>
                ) : (timeline?.events || []).length === 0 ? (
                  <div className="text-xs text-slate-400 py-6 text-center">該時段尚無任何排程或專注事件。</div>
                ) : (
                  <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
                    {timeline?.events.map((ev) => (
                      <div
                        key={`${ev.source_type}-${ev.id}`}
                        className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/60 flex items-center justify-between text-xs"
                      >
                        <div className="flex flex-col truncate pr-2">
                          <span className="font-semibold truncate">{ev.title}</span>
                          <span className="text-[10px] text-slate-400 font-mono">
                            {formatEventMeta(ev)}
                          </span>
                        </div>
                        <span className="text-[10px] px-2 py-0.5 rounded font-bold uppercase bg-slate-200 dark:bg-slate-700">
                          {ev.category}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            <div className="space-y-6">
              <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
                <h2 className="text-sm font-bold flex items-center gap-2">
                  <Timer className="w-4 h-4 text-rose-500" /> 專注番茄鐘控制器
                </h2>
                <input
                  type="text"
                  value={pomoTitle}
                  onChange={(e) => setPomoTitle(e.target.value)}
                  placeholder="專注任務名稱..."
                  className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
                />
                <div className="flex flex-col items-center justify-center p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/60 space-y-2">
                  <span className="text-xs text-slate-500 font-medium">{pomo?.task_title || pomoTitle}</span>
                  <span className="text-4xl font-extrabold font-mono">{formatPomoTime(pomo?.remaining_sec ?? 1500)}</span>
                  <div className="w-full h-1.5 bg-slate-200 dark:bg-slate-700 rounded-full overflow-hidden">
                    <div className="h-full bg-rose-500 transition-all duration-300" style={{ width: `${pomo?.progress_pct ?? 0}%` }} />
                  </div>
                  <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-700">
                    {pomo?.status || "IDLE"} ({pomo?.progress_pct ?? 0}%)
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  {pomo?.status === "running" ? (
                    <button onClick={async () => setPomo(await schedulerApi.pausePomodoro())} className="flex-1 py-2 rounded-xl bg-amber-500 text-white font-bold text-xs flex items-center justify-center gap-1.5">
                      <Pause className="w-3.5 h-3.5" /> 暫停
                    </button>
                  ) : pomo?.status === "paused" ? (
                    <button onClick={async () => setPomo(await schedulerApi.resumePomodoro())} className="flex-1 py-2 rounded-xl bg-emerald-600 text-white font-bold text-xs flex items-center justify-center gap-1.5">
                      <Play className="w-3.5 h-3.5" /> 繼續
                    </button>
                  ) : (
                    <button onClick={async () => setPomo(await schedulerApi.startPomodoro(pomoTitle, 1500))} className="flex-1 py-2 rounded-xl bg-rose-600 text-white font-bold text-xs flex items-center justify-center gap-1.5">
                      <Play className="w-3.5 h-3.5" /> 開始 25m 專注
                    </button>
                  )}
                  <button
                    onClick={async () => {
                      setPomo(await schedulerApi.stopPomodoro());
                      await loadData();
                    }}
                    disabled={pomo?.status === "idle" || !pomo}
                    className="p-2 rounded-xl border border-slate-200 dark:border-slate-700 text-slate-500 disabled:opacity-40"
                  >
                    <Square className="w-4 h-4" />
                  </button>
                </div>
              </div>

              <TimelineTodoList
                todos={todos.filter(t => t.kind === "todo" || t.kind === "reminder")}
                onAddTodo={handleAddTodo}
                onToggleTodo={handleToggleTodo}
              />
            </div>
          </div>
        </>
      )}
    </div>
  );
};
