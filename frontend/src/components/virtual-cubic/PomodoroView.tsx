import React from "react";
import { Pause, Square } from "lucide-react";
import type { PomodoroPayload } from "@/api/cubicWs";

interface Props {
  payload: PomodoroPayload;
}

export const PomodoroView: React.FC<Props> = ({ payload }) => {
  const formatTime = (seconds: number) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins.toString().padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
  };

  const isRunning = payload.status === "running";
  const isPaused = payload.status === "paused";

  return (
    <div className="flex flex-col justify-between h-full p-3.5 text-white bg-gradient-to-b from-slate-900 to-black select-none">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-800 pb-1.5">
        <span className="text-xs font-semibold text-rose-400 uppercase tracking-wider flex items-center gap-1.5">
          {isRunning ? (
            <span className="w-2 h-2 rounded-full bg-rose-500 animate-pulse" />
          ) : isPaused ? (
            <Pause className="w-3 h-3 text-amber-400" />
          ) : (
            <Square className="w-3 h-3 text-slate-400" />
          )}
          專注番茄鐘
        </span>
        <span className="text-[10px] uppercase font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">
          {payload.status}
        </span>
      </div>

      {/* Task Title & Countdown */}
      <div className="flex flex-col items-center justify-center my-auto">
        <span className="text-xs font-medium text-slate-300 truncate max-w-[220px] text-center mb-1">
          {payload.task_title || "專注任務"}
        </span>
        <span className="text-3xl font-extrabold tracking-tight font-mono text-slate-100">
          {formatTime(payload.remaining_sec || 0)}
        </span>
      </div>

      {/* Progress Bar & Percentage */}
      <div className="flex flex-col gap-1.5">
        <div className="flex items-center justify-between text-[10px] text-slate-400 font-mono">
          <span>進度</span>
          <span>{payload.progress_pct}%</span>
        </div>
        <div className="w-full h-2 bg-slate-800 rounded-full overflow-hidden border border-slate-700/60">
          <div
            className="h-full bg-gradient-to-r from-rose-500 to-amber-500 rounded-full transition-all duration-300"
            style={{ width: `${Math.min(100, Math.max(0, payload.progress_pct))}%` }}
          />
        </div>
      </div>
    </div>
  );
};
