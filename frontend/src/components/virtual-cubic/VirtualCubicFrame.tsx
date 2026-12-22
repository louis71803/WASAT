import React from "react";
import { useCubicStore } from "@/stores/useCubicStore";
import { IdleView } from "./IdleView";
import { FinancePopupView } from "./FinancePopupView";
import { PomodoroView } from "./PomodoroView";
import { AgentNotifyView } from "./AgentNotifyView";
import { BreakCompanionView } from "./BreakCompanionView";
import { ChevronLeft, ChevronRight, ChevronUp, ChevronDown, Circle } from "lucide-react";

export const VirtualCubicFrame: React.FC = () => {
  const {
    state,
    connected,
    remainingTtl,
    idlePayload,
    financePayload,
    pomodoroPayload,
    notifyPayload,
    breakPayload,
    sendKey,
  } = useCubicStore();

  const renderScreen = () => {
    switch (state) {
      case "FINANCE_POPUP":
        return <FinancePopupView payload={financePayload} />;
      case "POMODORO":
        return <PomodoroView payload={pomodoroPayload} />;
      case "AGENT_NOTIFY":
        return <AgentNotifyView payload={notifyPayload} />;
      case "BREAK_COMPANION":
        return <BreakCompanionView payload={breakPayload} />;
      case "IDLE":
      default:
        return <IdleView payload={idlePayload} />;
    }
  };

  return (
    <div className="flex flex-col items-center w-full">
      {/* 68x46mm Aspect Ratio Outer Body Shell */}
      <div className="relative w-full max-w-[290px] mx-auto aspect-cubic bg-gradient-to-br from-[#272320] via-[#1B1917] to-[#141210] p-3 rounded-2xl shadow-[0_10px_24px_-10px_rgba(20,18,16,0.55)] border border-[#342F2A]/60 flex flex-col justify-between">
        {/* Hardware Status Header */}
        <div className="flex items-center justify-between text-[10px] text-slate-400 font-mono mb-1.5 px-1">
          <div className="flex items-center gap-1.5">
            <span
              className={`w-2 h-2 rounded-full ${
                connected
                  ? "bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.8)]"
                  : "bg-rose-500 animate-pulse"
              }`}
            />
            <span className="font-semibold">
              {connected ? "HoloCubic Online" : "Connecting..."}
            </span>
          </div>
          <div className="flex items-center gap-2">
            {remainingTtl > 0 && (
              <span className="text-amber-400 font-bold bg-amber-950/80 px-1 rounded">
                TTL: {remainingTtl}s
              </span>
            )}
            <span className="text-slate-500 uppercase">{state}</span>
          </div>
        </div>

        {/* Inner 320x240 LCD Glass Frame */}
        <div className="relative w-full flex-1 rounded-lg overflow-hidden border border-[#2C2723] shadow-inner bg-[#0F0E0D]">
          {renderScreen()}
        </div>

        {/* HoloCubic Glass Bezel Brand */}
        <div className="text-center mt-1">
          <span className="text-[9px] tracking-widest font-mono text-slate-500 uppercase">
            HoloCubic · 68×46 mm
          </span>
        </div>
      </div>

      {/* 5 Physical/Virtual Control Keys (LEFT, RIGHT, UP, DOWN, HOME) */}
      <div className="flex items-center gap-1.5 mt-2.5 bg-[#1B1917]/90 p-1.5 rounded-xl border border-[#342F2A]/70 shadow-sm">
        <button
          onClick={() => sendKey("LEFT")}
          title="LEFT (切換上一頁)"
          className="p-1.5 rounded-lg bg-[#2A2622] hover:bg-[#38322C] active:scale-95 text-[#D8CFC4] transition-all text-xs flex items-center justify-center shadow-sm"
        >
          <ChevronLeft className="w-4 h-4" />
        </button>
        <button
          onClick={() => sendKey("UP")}
          title="UP (上/標記已讀)"
          className="p-1.5 rounded-lg bg-[#2A2622] hover:bg-[#38322C] active:scale-95 text-[#D8CFC4] transition-all text-xs flex items-center justify-center shadow-sm"
        >
          <ChevronUp className="w-4 h-4" />
        </button>
        <button
          onClick={() => sendKey("HOME")}
          title="HOME (關閉彈窗回待機)"
          className="px-2.5 py-1.5 rounded-lg bg-[#D97757] hover:bg-[#C46344] active:scale-95 text-white font-bold transition-all text-xs flex items-center gap-1 shadow-sm"
        >
          <Circle className="w-3.5 h-3.5 fill-current" />
          <span>HOME</span>
        </button>
        <button
          onClick={() => sendKey("DOWN")}
          title="DOWN (下)"
          className="p-1.5 rounded-lg bg-[#2A2622] hover:bg-[#38322C] active:scale-95 text-[#D8CFC4] transition-all text-xs flex items-center justify-center shadow-sm"
        >
          <ChevronDown className="w-4 h-4" />
        </button>
        <button
          onClick={() => sendKey("RIGHT")}
          title="RIGHT (切換下一頁)"
          className="p-1.5 rounded-lg bg-[#2A2622] hover:bg-[#38322C] active:scale-95 text-[#D8CFC4] transition-all text-xs flex items-center justify-center shadow-sm"
        >
          <ChevronRight className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};
