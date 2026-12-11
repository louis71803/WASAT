import React from "react";
import { Bell, Info, AlertTriangle } from "lucide-react";
import type { AgentNotifyPayload } from "@/api/cubicWs";

interface Props {
  payload: AgentNotifyPayload;
}

export const AgentNotifyView: React.FC<Props> = ({ payload }) => {
  const getLevelBadge = (level: string) => {
    switch (level) {
      case "warning":
        return {
          icon: <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />,
          color: "text-amber-400 border-amber-500/40 bg-amber-950/60",
        };
      case "info":
        return {
          icon: <Info className="w-3.5 h-3.5 text-sky-400" />,
          color: "text-sky-400 border-sky-500/40 bg-sky-950/60",
        };
      default:
        return {
          icon: <Bell className="w-3.5 h-3.5 text-indigo-400" />,
          color: "text-indigo-400 border-indigo-500/40 bg-indigo-950/60",
        };
    }
  };

  const badge = getLevelBadge(payload.level || "reminder");

  return (
    <div className="flex flex-col justify-between h-full p-3.5 text-white bg-gradient-to-b from-slate-900 to-black select-none">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-800 pb-1.5">
        <span className={`text-[11px] font-semibold px-2 py-0.5 rounded border flex items-center gap-1.5 ${badge.color}`}>
          {badge.icon}
          {payload.level?.toUpperCase() || "REMINDER"}
        </span>
        <span className="text-[10px] text-slate-400 font-mono">
          {payload.avatar_mood}
        </span>
      </div>

      {/* Notification Title & Body */}
      <div className="my-auto flex flex-col gap-1.5 bg-slate-800/60 p-2.5 rounded-lg border border-slate-700/50">
        <span className="text-xs font-bold text-slate-100 truncate">
          {payload.title || "通知提醒"}
        </span>
        <p className="text-[11px] text-slate-300 line-clamp-3 leading-relaxed">
          {payload.message || "您有一則新提醒。"}
        </p>
      </div>

      {/* Footer hint */}
      <div className="text-[9px] text-slate-500 flex items-center justify-between font-mono">
        <span>按 HOME 鍵關閉</span>
        <span>W.A.S.A.T. AGENT</span>
      </div>
    </div>
  );
};
