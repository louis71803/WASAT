import { useEffect, useState } from "react";
import { schedulerApi, type PomodoroStatusResponse } from "@/api/scheduler";
import { useCubicStore } from "@/stores/useCubicStore";
import { toActivePomodoroState, useOnboardingDemoStore } from "@/stores/useOnboardingDemoStore";

export interface ActivePomodoroState {
  active: boolean;
  status: PomodoroStatusResponse["status"];
  taskTitle: string;
  remainingSec: number;
  totalSec: number;
  ratio: number;
}

const POLL_INTERVAL_MS = 30_000;
const IDLE_STATE: ActivePomodoroState = {
  active: false, status: "idle", taskTitle: "", remainingSec: 0, totalSec: 0, ratio: 0,
};

function normalizeStatus(raw: string): PomodoroStatusResponse["status"] {
  return raw === "running" || raw === "paused" || raw === "completed" || raw === "aborted" ? raw : "idle";
}

function buildState(status: string, taskTitle: string, remainingSec: number, totalSec: number): ActivePomodoroState {
  const norm = normalizeStatus(status);
  const active = norm === "running" || norm === "paused";
  const safeTotal = Math.max(0, Math.floor(totalSec));
  const safeRem = Math.max(0, Math.floor(remainingSec));
  const ratio = active && safeTotal > 0 ? Math.max(0, Math.min(1, safeRem / safeTotal)) : 0;
  return {
    active, status: norm, taskTitle: taskTitle.trim(),
    remainingSec: active ? safeRem : 0, totalSec: active ? safeTotal : 0, ratio,
  };
}

export function formatPomodoroClock(seconds: number): string {
  const clamped = Math.max(0, Math.floor(seconds));
  const mins = Math.floor(clamped / 60);
  const secs = clamped % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function useActivePomodoro(): ActivePomodoroState {
  const cubicState = useCubicStore((s) => s.state);
  const pomodoroPayload = useCubicStore((s) => s.pomodoroPayload);
  const demoActive = useOnboardingDemoStore((s) => s.active);
  const demoPomoRaw = useOnboardingDemoStore((s) => s.demoPomodoro);
  const [pomo, setPomo] = useState<ActivePomodoroState>(IDLE_STATE);

  useEffect(() => {
    if (cubicState !== "POMODORO") return;
    setPomo(buildState(pomodoroPayload.status, pomodoroPayload.task_title || "", pomodoroPayload.remaining_sec, pomodoroPayload.total_sec));
  }, [cubicState, pomodoroPayload]);

  useEffect(() => {
    let cancelled = false;
    const sync = async () => {
      if (document.visibilityState !== "visible") return;
      try {
        const res = await schedulerApi.getCurrentPomodoro();
        if (!cancelled) setPomo(buildState(res.status, res.task_title || "", res.remaining_sec, res.duration_sec));
      } catch {
        // Keep previous state on transient errors
      }
    };
    void sync();
    const poll = window.setInterval(() => void sync(), POLL_INTERVAL_MS);
    const onVis = () => { if (document.visibilityState === "visible") void sync(); };
    document.addEventListener("visibilitychange", onVis);
    return () => {
      cancelled = true;
      window.clearInterval(poll);
      document.removeEventListener("visibilitychange", onVis);
    };
  }, []);

  useEffect(() => {
    if (pomo.status !== "running") return;
    const tick = window.setInterval(() => {
      let hitZero = false;
      setPomo((prev) => {
        if (prev.status !== "running") return prev;
        const nextRem = Math.max(0, prev.remainingSec - 1);
        if (prev.remainingSec > 0 && nextRem === 0) hitZero = true;
        return buildState(prev.status, prev.taskTitle, nextRem, prev.totalSec);
      });
      if (hitZero) {
        schedulerApi.getCurrentPomodoro()
          .then((res) => setPomo(buildState(res.status, res.task_title || "", res.remaining_sec, res.duration_sec)))
          .catch(() => undefined);
      }
    }, 1000);
    return () => window.clearInterval(tick);
  }, [pomo.status]);

  if (demoActive && demoPomoRaw) {
    const demoState = toActivePomodoroState(demoPomoRaw);
    if (demoState) return demoState;
  }

  return pomo;
}
