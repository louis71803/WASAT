import React, { useState, useEffect } from "react";
import { Clock, Calendar, Moon, Sparkles, AlertCircle } from "lucide-react";
import type { IdlePayload } from "@/api/cubicWs";

interface Props {
  payload: IdlePayload;
}

const WEEKDAYS = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"];

function computeLocalClock(): { timeStr: string; dateStr: string } {
  const now = new Date();
  const hh = now.getHours().toString().padStart(2, "0");
  const mm = now.getMinutes().toString().padStart(2, "0");
  const mon = (now.getMonth() + 1).toString().padStart(2, "0");
  const day = now.getDate().toString().padStart(2, "0");
  const wk = WEEKDAYS[now.getDay()];
  return { timeStr: `${hh}:${mm}`, dateStr: `${mon}/${day} ${wk}` };
}

export const IdleView: React.FC<Props> = ({ payload }) => {
  const [localClock, setLocalClock] = useState(computeLocalClock);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setLocalClock(computeLocalClock());
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  const getMoodIcon = (mood: string) => {
    switch (mood) {
      case "sleepy":
        return <Moon className="w-4 h-4 text-indigo-400" />;
      case "happy":
        return <Sparkles className="w-4 h-4 text-amber-400" />;
      default:
        return <Clock className="w-4 h-4 text-emerald-400" />;
    }
  };

  return (
    <div className="flex flex-col justify-between h-full p-4 text-white bg-gradient-to-b from-slate-900 to-black select-none">
      {/* Top status bar */}
      <div className="flex items-center justify-between text-xs text-slate-400">
        <span className="flex items-center gap-1.5 font-medium">
          <Calendar className="w-3.5 h-3.5" />
          {localClock.dateStr || payload.date_str}
        </span>
        <div className="flex items-center gap-2">
          {payload.unread_count > 0 && (
            <span className="flex items-center gap-1 px-1.5 py-0.5 text-[10px] bg-red-500/80 rounded-full font-bold">
              <AlertCircle className="w-3 h-3" />
              {payload.unread_count}
            </span>
          )}
          {getMoodIcon(payload.mood)}
        </div>
      </div>

      {/* Center Clock */}
      <div className="flex flex-col items-center justify-center my-auto">
        <span className="text-4xl font-extrabold tracking-tight font-mono text-slate-100 drop-shadow-md">
          {localClock.timeStr || payload.time_str}
        </span>
        <span className="text-[11px] text-slate-400 uppercase tracking-widest mt-1">
          {payload.mood} mode
        </span>
      </div>

      {/* Bottom Schedule Card */}
      <div className="bg-slate-800/80 border border-slate-700/60 rounded-lg p-2 flex items-center justify-between">
        <span className="text-[11px] text-slate-300 truncate max-w-[200px]">
          {payload.next_event || "無即將到來日程"}
        </span>
        <span className="text-[9px] text-emerald-400 bg-emerald-950/80 px-1.5 py-0.5 rounded font-mono">
          NEXT
        </span>
      </div>
    </div>
  );
};
