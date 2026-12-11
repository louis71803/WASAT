import React, { useEffect } from "react";
import { useCubicStore } from "@/stores/useCubicStore";
import { cubicWsClient } from "@/api/cubicWs";
import { IdleView } from "./IdleView";
import { FinancePopupView } from "./FinancePopupView";
import { PomodoroView } from "./PomodoroView";
import { AgentNotifyView } from "./AgentNotifyView";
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
    setUpdate,
    setConnected,
    tickTtl,
    sendKey,
  } = useCubicStore();

  useEffect(() => {
    cubicWsClient.connect(
      (update) => setUpdate(update),
      (conn) => setConnected(conn)
    );

    const ttlInterval = window.setInterval(() => {
      tickTtl();
    }, 1000);

    return () => {
      clearInterval(ttlInterval);
      cubicWsClient.disconnect();
    };
  }, [setUpdate, setConnected, tickTtl]);

  const renderScreen = () => {
    switch (state) {
      case "FINANCE_POPUP":
        return <FinancePopupView payload={financePayload} />;
      case "POMODORO":
        return <PomodoroView payload={pomodoroPayload} />;
      case "AGENT_NOTIFY":
        return <AgentNotifyView payload={notifyPayload} />;
      case "IDLE":
      default:
        return <IdleView payload={idlePayload} />;
    }
  };

  return (
    <div className="flex flex-col items-center">
      {/* 68x46mm Aspect Ratio Outer Body Shell */}
      <div className="relative w-72 sm:w-80 aspect-cubic bg-gradient-to-br from-slate-800 via-slate-900 to-black p-3.5 rounded-2xl shadow-2xl border border-slate-700/80 flex flex-col justify-between">
        {/* Hardware Status Header */}
        <div className="flex items-center justify-between text-[10px] text-slate-400 font-mono mb-1.5 px-1">
          <div className="flex items-center gap-1.5">
            <span
              className={`w-2 h-2 rounded-full ${
                connected ? "bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.8)]" : "bg-rose-500 animate-pulse"
              }`}
            />
            <span className="font-semibold">{connected ? "HoloCubic Online" : "Connecting..."}</span>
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
        <div className="relative w-full flex-1 rounded-lg overflow-hidden border-2 border-slate-950 shadow-inner bg-black">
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
      <div className="flex items-center gap-2 mt-3 bg-slate-900/90 dark:bg-slate-950/90 p-2 rounded-xl border border-slate-800 shadow-md">
        <button
          onClick={() => sendKey("LEFT")}
          title="LEFT (切換上一頁)"
          className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 active:scale-95 text-slate-300 transition-all text-xs flex items-center justify-center shadow"
        >
          <ChevronLeft className="w-4 h-4" />
        </button>
        <button
          onClick={() => sendKey("UP")}
          title="UP (上/標記已讀)"
          className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 active:scale-95 text-slate-300 transition-all text-xs flex items-center justify-center shadow"
        >
          <ChevronUp className="w-4 h-4" />
        </button>
        <button
          onClick={() => sendKey("HOME")}
          title="HOME (關閉彈窗回待機)"
          className="px-3 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 active:scale-95 text-white font-bold transition-all text-xs flex items-center gap-1 shadow"
        >
          <Circle className="w-3.5 h-3.5 fill-current" />
          <span>HOME</span>
        </button>
        <button
          onClick={() => sendKey("DOWN")}
          title="DOWN (下)"
          className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 active:scale-95 text-slate-300 transition-all text-xs flex items-center justify-center shadow"
        >
          <ChevronDown className="w-4 h-4" />
        </button>
        <button
          onClick={() => sendKey("RIGHT")}
          title="RIGHT (切換下一頁)"
          className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 active:scale-95 text-slate-300 transition-all text-xs flex items-center justify-center shadow"
        >
          <ChevronRight className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};
