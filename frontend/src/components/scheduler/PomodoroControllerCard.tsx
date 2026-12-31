import React from "react";
import { Pause, Play, Square, Timer } from "lucide-react";
import type { PomodoroStatusResponse } from "@/api/scheduler";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";

interface Props {
  pomo: PomodoroStatusResponse | null;
  pomoTitle: string;
  demoLocked?: boolean;
  onChangeTitle: (title: string) => void;
  onStart: () => Promise<void>;
  onPause: () => Promise<void>;
  onResume: () => Promise<void>;
  onStop: () => Promise<void>;
}

function formatPomoTime(sec: number): string {
  const clamped = Math.max(0, Math.floor(sec));
  const m = Math.floor(clamped / 60).toString().padStart(2, "0");
  const s = (clamped % 60).toString().padStart(2, "0");
  return `${m}:${s}`;
}

export const PomodoroControllerCard: React.FC<Props> = ({
  pomo,
  pomoTitle,
  demoLocked = false,
  onChangeTitle,
  onStart,
  onPause,
  onResume,
  onStop,
}) => {
  const status = pomo?.status ?? "idle";
  const progressPct = Math.min(100, Math.max(0, Math.round(pomo?.progress_pct ?? 0)));

  return (
    <WarmInteractiveCard
      glowTone="terracotta"
      padding="md"
      contentClassName="space-y-3.5"
      mascotRail="timeline-pomo"
      dataTourId="timeline-pomodoro"
    >
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-sm font-extrabold flex items-center gap-2">
          <Timer className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" /> 專注番茄鐘控制器
        </h2>
        {demoLocked && (
          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D]">
            示範模式
          </span>
        )}
      </div>

      <input
        type="text"
        value={pomo?.task_title && demoLocked ? pomo.task_title : pomoTitle}
        readOnly={demoLocked}
        onChange={(e) => {
          if (!demoLocked) onChangeTitle(e.target.value);
        }}
        placeholder="專注任務名稱..."
        className="w-full px-3 py-1.5 text-xs rounded-xl border border-[#DFD4C4] dark:border-[#3A342E] bg-[var(--wasat-surface-muted)]"
      />

      <div className="flex flex-col items-center justify-center p-4 rounded-2xl bg-[var(--wasat-surface-muted)]/85 border border-[var(--wasat-border)] space-y-2">
        <span className="text-xs text-[var(--wasat-text-muted)] font-medium">
          {pomo?.task_title || pomoTitle}
        </span>
        <span className="text-4xl font-extrabold font-mono tabular-nums">
          {formatPomoTime(pomo?.remaining_sec ?? 1500)}
        </span>
        <div className="w-full h-1.5 bg-[var(--wasat-border)] rounded-full overflow-hidden">
          <div
            className={`h-full transition-all duration-300 ${
              status === "completed"
                ? "bg-[#4F8A6E] dark:bg-[#6EB08F]"
                : "bg-[#D97757] dark:bg-[#E88D6D]"
            }`}
            style={{ width: `${progressPct}%` }}
          />
        </div>
        <span className="text-[10px] uppercase font-mono px-2.5 py-0.5 rounded-full bg-[var(--wasat-surface)] border border-[var(--wasat-border)] text-[var(--wasat-text-muted)]">
          {status || "IDLE"} ({progressPct}%)
        </span>
      </div>

      <div className="flex items-center gap-2">
        {status === "running" ? (
          <button
            type="button"
            disabled={demoLocked}
            onClick={() => { if (!demoLocked) void onPause(); }}
            className="flex-1 py-2 rounded-xl bg-amber-500 hover:bg-amber-600 text-white font-bold text-xs flex items-center justify-center gap-1.5 shadow-sm transition-colors disabled:opacity-75"
          >
            <Pause className="w-3.5 h-3.5" /> 暫停
          </button>
        ) : status === "paused" ? (
          <button
            type="button"
            disabled={demoLocked}
            onClick={() => { if (!demoLocked) void onResume(); }}
            className="flex-1 py-2 rounded-xl bg-[#4F8A6E] hover:bg-[#41755C] text-white font-bold text-xs flex items-center justify-center gap-1.5 shadow-sm transition-colors disabled:opacity-75"
          >
            <Play className="w-3.5 h-3.5" /> 繼續
          </button>
        ) : (
          <button
            type="button"
            disabled={demoLocked}
            onClick={() => { if (!demoLocked) void onStart(); }}
            className="flex-1 py-2 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold text-xs flex items-center justify-center gap-1.5 shadow-sm transition-colors disabled:opacity-75"
          >
            <Play className="w-3.5 h-3.5" /> 開始 25m 專注
          </button>
        )}
        <button
          type="button"
          onClick={() => { if (!demoLocked) void onStop(); }}
          disabled={demoLocked || status === "idle" || !pomo}
          className="p-2 rounded-xl border border-[var(--wasat-border)] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] disabled:opacity-40"
        >
          <Square className="w-4 h-4" />
        </button>
      </div>
    </WarmInteractiveCard>
  );
};
