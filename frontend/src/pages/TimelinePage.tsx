import React, { useState, useEffect, useCallback, useMemo } from "react";
import {
  schedulerApi,
  type TimelineResponse,
  type ScheduleItemResponse,
  type PomodoroStatusResponse,
} from "@/api/scheduler";
import { useCubicStore } from "@/stores/useCubicStore";
import { mergeDemoTimeline, useOnboardingDemoStore } from "@/stores/useOnboardingDemoStore";
import { TimelineCharts } from "@/components/charts/TimelineCharts";
import { PomodoroControllerCard } from "@/components/scheduler/PomodoroControllerCard";
import { TimelineEventList } from "@/components/scheduler/TimelineEventList";
import { TimelineTodoList } from "@/components/scheduler/TimelineTodoList";
import { MonthlyReportView } from "@/components/reports/MonthlyReportView";
import { WarmDatePicker } from "@/components/common/WarmDatePicker";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import {
  buildAppPath,
  pushAppRoute,
  type TimelineSubTab,
} from "@/utils/navigation";
import { BarChart3, Calendar } from "lucide-react";

interface TimelinePageProps {
  subTab?: TimelineSubTab;
  onSubTabChange?: (next: TimelineSubTab) => void;
}

export const TimelinePage: React.FC<TimelinePageProps> = ({
  subTab: controlledSubTab,
  onSubTabChange,
}) => {
  const [localSubTab, setLocalSubTab] = useState<TimelineSubTab>(controlledSubTab ?? "timeline");
  const subTab: TimelineSubTab = controlledSubTab ?? localSubTab;

  const [view, setView] = useState<"day" | "week" | "month">("day");
  const [targetDate, setTargetDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [timeline, setTimeline] = useState<TimelineResponse | null>(null);
  const [todos, setTodos] = useState<ScheduleItemResponse[]>([]);
  const [pomo, setPomo] = useState<PomodoroStatusResponse | null>(null);
  const [pomoTitle, setPomoTitle] = useState("開發專注時段");
  const [loading, setLoading] = useState(true);

  const { state: cubicState, pomodoroPayload } = useCubicStore();
  const demoActive = useOnboardingDemoStore((s) => s.active);
  const demoPomo = useOnboardingDemoStore((s) => s.demoPomodoro);
  const demoEvent = useOnboardingDemoStore((s) => s.demoTimelineEvent);
  const demoFocusBonusMin = useOnboardingDemoStore((s) => s.demoFocusBonusMin);

  const handleSubTabChange = (next: TimelineSubTab) => {
    setLocalSubTab(next);
    if (onSubTabChange) onSubTabChange(next);
    else pushAppRoute(buildAppPath("timeline", next));
  };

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
    void loadData();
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
    if (demoActive || pomo?.status !== "running") return;
    const interval = window.setInterval(() => {
      schedulerApi
        .getCurrentPomodoro()
        .then((res) => {
          setPomo(res);
          if (res.status === "completed") void loadData();
        })
        .catch(() => null);
    }, 1000);
    return () => clearInterval(interval);
  }, [demoActive, pomo?.status, loadData]);

  const effectiveTimeline = useMemo(
    () => (demoActive ? mergeDemoTimeline(timeline, demoEvent, demoFocusBonusMin, view, targetDate) : timeline),
    [demoActive, timeline, demoEvent, demoFocusBonusMin, view, targetDate]
  );
  const effectivePomo = demoActive && demoPomo ? demoPomo : pomo;

  const handleAddTodo = async (title: string) => {
    await schedulerApi.createItem({ kind: "todo", title, category: "general" });
    setTodos(await schedulerApi.listItems("todo", "pending"));
    await loadData();
  };

  const handleToggleTodo = async (id: number) => {
    await schedulerApi.updateItem(id, { status: "done" });
    setTodos((prev) => prev.filter((t) => t.id !== id));
    await loadData();
  };

  return (
    <div className="max-w-[1440px] mx-auto space-y-4">
      <div data-tour-id="timeline-toolbar" className="space-y-3">
        <header className="flex flex-wrap items-end justify-between gap-3 px-1">
          <div>
            <h1 className="text-xl md:text-2xl font-bold tracking-tight text-[var(--wasat-text)]">
              時間線 & 專注統計
            </h1>
            <p className="text-xs text-[var(--wasat-text-muted)] mt-0.5">
              聚合日、週、月行程與番茄鐘專注紀錄，精確分析時間分配
            </p>
          </div>

          <div className="flex items-center gap-1 p-1 bg-[#FFFDF9]/85 dark:bg-[#211E1B]/85 backdrop-blur-md border border-dashed border-[#DFD4C4] dark:border-[#3A342E] shadow-sm rounded-2xl text-xs font-bold">
            <button
              type="button"
              onClick={() => handleSubTabChange("timeline")}
              className={`flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl transition ${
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
              onClick={() => handleSubTabChange("reports")}
              className={`flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl transition ${
                subTab === "reports"
                  ? "bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                  : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
              }`}
            >
              <BarChart3 className="w-3.5 h-3.5" />
              <span>月度總結報表</span>
            </button>
          </div>
        </header>

        {subTab === "timeline" && (
          <div className="flex flex-wrap items-center justify-end gap-2.5 px-1">
            <WarmDatePicker
              value={targetDate}
              onChange={(ymd) => { if (ymd) setTargetDate(ymd); }}
              className="border-dashed bg-[#FFFDF9]/85 dark:bg-[#211E1B]/85 backdrop-blur-md"
            />
            <div className="flex items-center gap-1 bg-[#FFFDF9]/85 dark:bg-[#211E1B]/85 backdrop-blur-md p-1 rounded-xl text-xs font-bold border border-dashed border-[#DFD4C4] dark:border-[#3A342E]">
              {(["day", "week", "month"] as const).map((v) => (
                <button
                  key={v}
                  type="button"
                  onClick={() => setView(v)}
                  className={`px-3 py-1 rounded-lg uppercase transition ${
                    view === v
                      ? "bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                      : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
                  }`}
                >
                  {v}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>

      {subTab === "reports" ? (
        <MonthlyReportView />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="lg:col-span-2 space-y-4">
              <div data-tour-id="timeline-kpis" className="grid grid-cols-3 gap-4">
                <WarmInteractiveCard glowTone="neutral" padding="md">
                  <span className="text-xs text-[var(--wasat-text-muted)] font-medium block">總事件數</span>
                  <span className="text-2xl font-extrabold font-mono mt-1 block">{effectiveTimeline?.total_events || 0}</span>
                </WarmInteractiveCard>
                <WarmInteractiveCard glowTone="sage" padding="md">
                  <span className="text-xs text-[var(--wasat-text-muted)] font-medium block">完成事件</span>
                  <span className="text-2xl font-extrabold font-mono text-[#4F8A6E] dark:text-[#6EB08F] mt-1 block">{effectiveTimeline?.completed_events || 0}</span>
                </WarmInteractiveCard>
                <WarmInteractiveCard glowTone="terracotta" padding="md">
                  <span className="text-xs text-[var(--wasat-text-muted)] font-medium block">專注時數</span>
                  <span className="text-2xl font-extrabold font-mono text-[#D97757] dark:text-[#E88D6D] mt-1 block">
                    {((effectiveTimeline?.total_focus_minutes || 0) / 60).toFixed(1)} h
                  </span>
                </WarmInteractiveCard>
              </div>

              <TimelineCharts stats={effectiveTimeline?.category_stats || []} />

              <div data-tour-id="timeline-events">
                <TimelineEventList
                  events={effectiveTimeline?.events || []}
                  loading={loading}
                  onRefresh={loadData}
                />
              </div>
            </div>

            <div className="space-y-4">
              <PomodoroControllerCard
                pomo={effectivePomo}
                pomoTitle={pomoTitle}
                demoLocked={demoActive}
                onChangeTitle={setPomoTitle}
                onStart={async () => setPomo(await schedulerApi.startPomodoro(pomoTitle, 1500))}
                onPause={async () => setPomo(await schedulerApi.pausePomodoro())}
                onResume={async () => setPomo(await schedulerApi.resumePomodoro())}
                onStop={async () => {
                  setPomo(await schedulerApi.stopPomodoro());
                  await loadData();
                }}
              />

              <TimelineTodoList
                todos={todos.filter((t) => t.kind === "todo" || t.kind === "reminder")}
                onAddTodo={handleAddTodo}
                onToggleTodo={handleToggleTodo}
                onRefresh={loadData}
              />
            </div>
          </div>
      )}
    </div>
  );
};
