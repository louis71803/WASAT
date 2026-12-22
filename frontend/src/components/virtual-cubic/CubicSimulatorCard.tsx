import React, { useState } from "react";
import { Radio, Play } from "lucide-react";
import { request } from "@/api/client";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";

export const CubicSimulatorCard: React.FC = () => {
  const [simTitle, setSimTitle] = useState("測試彈窗標題");
  const [simMsg, setSimMsg] = useState("這是一則來自管理面板的模擬通知");
  const [simAmount, setSimAmount] = useState(280);
  const [simCategory, setSimCategory] = useState("餐飲");
  const [simPosting, setSimPosting] = useState(false);

  const handleSimulateCubic = async (
    state: "IDLE" | "FINANCE_POPUP" | "POMODORO" | "AGENT_NOTIFY"
  ) => {
    setSimPosting(true);
    try {
      await request("/api/v1/cubic/simulate", {
        method: "POST",
        body: JSON.stringify({
          state,
          title: simTitle,
          message: simMsg,
          amount: simAmount,
          category: simCategory,
          ttl_sec: 12,
        }),
      });
    } catch (e) {
      console.error("Cubic simulate failed:", e);
    } finally {
      setSimPosting(false);
    }
  };

  return (
    <WarmInteractiveCard glowTone="amber" padding="md" contentClassName="space-y-4">
      <h2 className="text-sm font-bold text-slate-900 dark:text-slate-100 flex items-center gap-2">
        <Radio className="w-4 h-4 text-amber-500" />
        HoloCubic 終端四態模擬測試
      </h2>
      <p className="text-xs text-slate-500">
        透過 REST 端點主動向所有連線中的實體/虛擬終端推播指定狀態與畫面
      </p>

      <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">測試標題</label>
          <input
            type="text"
            value={simTitle}
            onChange={(e) => setSimTitle(e.target.value)}
            className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
          />
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">金額</label>
          <input
            type="number"
            value={simAmount}
            onChange={(e) => setSimAmount(parseFloat(e.target.value) || 0)}
            className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono"
          />
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">分類</label>
          <input
            type="text"
            value={simCategory}
            onChange={(e) => setSimCategory(e.target.value)}
            className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
          />
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">提醒內文</label>
          <input
            type="text"
            value={simMsg}
            onChange={(e) => setSimMsg(e.target.value)}
            className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
          />
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-3 pt-1">
        <button
          type="button"
          onClick={() => handleSimulateCubic("IDLE")}
          disabled={simPosting}
          className="px-3.5 py-2 rounded-xl bg-slate-700 hover:bg-slate-600 text-white text-xs font-bold flex items-center gap-1.5"
        >
          <Play className="w-3.5 h-3.5" />
          待機時鐘 (IDLE)
        </button>
        <button
          type="button"
          onClick={() => handleSimulateCubic("FINANCE_POPUP")}
          disabled={simPosting}
          className="px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold flex items-center gap-1.5"
        >
          <Play className="w-3.5 h-3.5" />
          記帳彈窗 (FINANCE)
        </button>
        <button
          type="button"
          onClick={() => handleSimulateCubic("POMODORO")}
          disabled={simPosting}
          className="px-3.5 py-2 rounded-xl bg-rose-600 hover:bg-rose-500 text-white text-xs font-bold flex items-center gap-1.5"
        >
          <Play className="w-3.5 h-3.5" />
          番茄鐘 (POMODORO)
        </button>
        <button
          type="button"
          onClick={() => handleSimulateCubic("AGENT_NOTIFY")}
          disabled={simPosting}
          className="px-3.5 py-2 rounded-xl bg-[#D97757] hover:bg-[#C46344] text-white text-xs font-bold flex items-center gap-1.5"
        >
          <Play className="w-3.5 h-3.5" />
          助理提醒 (NOTIFY)
        </button>
      </div>
    </WarmInteractiveCard>
  );
};
