import React from "react";
import { Activity, Droplets, Eye, Wind } from "lucide-react";
import type { BreakCompanionPayload } from "@/api/cubicWs";

interface Props {
  payload: BreakCompanionPayload;
}

const ACTION_VISUAL: Record<
  BreakCompanionPayload["avatar_action"],
  { badge: string; accent: string; bar: string }
> = {
  drink_water: {
    badge: "喝水補水",
    accent: "text-sky-300",
    bar: "from-sky-400 to-cyan-300",
  },
  look_far: {
    badge: "20-20-20 遠眺",
    accent: "text-emerald-300",
    bar: "from-emerald-400 to-teal-300",
  },
  stretch: {
    badge: "起身伸展",
    accent: "text-amber-300",
    bar: "from-amber-400 to-orange-300",
  },
  breathe: {
    badge: "深呼吸放鬆",
    accent: "text-violet-300",
    bar: "from-violet-400 to-indigo-300",
  },
};

function formatCountdown(sec: number): string {
  const safe = Math.max(0, Math.floor(sec));
  const mins = Math.floor(safe / 60);
  const rem = safe % 60;
  return `${String(mins).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

export const BreakCompanionView: React.FC<Props> = ({ payload }) => {
  const style = ACTION_VISUAL[payload.avatar_action] ?? ACTION_VISUAL.drink_water;
  const pct = Math.min(100, Math.max(0, payload.progress_pct));

  const renderIcon = () => {
    const cls = `w-6 h-6 ${style.accent} animate-pulse`;
    switch (payload.avatar_action) {
      case "look_far":
        return <Eye className={cls} />;
      case "stretch":
        return <Activity className={cls} />;
      case "breathe":
        return <Wind className={cls} />;
      case "drink_water":
      default:
        return <Droplets className={cls} />;
    }
  };

  return (
    <div className="flex flex-col justify-between h-full p-3 text-white bg-gradient-to-b from-teal-950 via-slate-900 to-black select-none">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-teal-800/60 pb-1">
        <span className={`text-[10px] font-bold tracking-wide ${style.accent} truncate`}>
          {payload.title || "微休息陪做"}
        </span>
        <span className="text-[9px] font-mono px-1.5 py-0.5 rounded bg-teal-900/70 text-teal-200 shrink-0">
          {payload.break_type === "long" ? "長休息" : style.badge}
        </span>
      </div>

      {/* Animated Icon + Suggestion + Countdown */}
      <div className="flex items-center gap-2.5 my-auto px-0.5">
        <div className="w-11 h-11 rounded-xl bg-white/5 border border-white/10 flex items-center justify-center shrink-0">
          {renderIcon()}
        </div>
        <div className="min-w-0 flex-1 space-y-0.5">
          <div className="text-xl font-extrabold font-mono leading-none text-white">
            {formatCountdown(payload.remaining_sec)}
          </div>
          <p className="text-[10px] text-slate-200 leading-snug line-clamp-2">
            {payload.suggestion}
          </p>
        </div>
      </div>

      {/* Progress bar & Hardware Key Hints */}
      <div className="space-y-1">
        <div className="w-full h-1.5 bg-slate-800 rounded-full overflow-hidden border border-slate-700/60">
          <div
            className={`h-full bg-gradient-to-r ${style.bar} rounded-full transition-all duration-300`}
            style={{ width: `${pct}%` }}
          />
        </div>
        <div className="text-[9px] text-center font-mono text-slate-400 tracking-tight">
          ◀ 略過 · ● 完成 · ▶ 延後
        </div>
      </div>
    </div>
  );
};
