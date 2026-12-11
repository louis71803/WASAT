import React from "react";
import { PieChart, Pie, Cell, ResponsiveContainer } from "recharts";
import type { FinancePopupPayload } from "@/api/cubicWs";

interface Props {
  payload: FinancePopupPayload;
}

export const FinancePopupView: React.FC<Props> = ({ payload }) => {
  const chartData = (payload.top_categories || []).map((c) => ({
    name: c.name,
    value: c.amount,
    color: c.color || "#F97316",
  }));

  const currency = payload.last_tx?.currency || "TWD";

  return (
    <div className="flex flex-col justify-between h-full p-3 text-white bg-gradient-to-b from-slate-900 to-black select-none">
      {/* Header Badge */}
      <div className="flex items-center justify-between border-b border-slate-800 pb-1.5">
        <span className="text-xs font-semibold text-emerald-400 uppercase tracking-wider flex items-center gap-1">
          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
          記帳完成
        </span>
        <span className="text-[11px] font-mono text-slate-400">
          本日 {currency} {payload.today_spent}
        </span>
      </div>

      {/* Main Tx Detail & Pie */}
      <div className="flex items-center justify-between my-1">
        <div className="flex flex-col max-w-[130px]">
          <span className="text-xs text-slate-400 truncate">
            {payload.last_tx?.category || "支出"}
          </span>
          <span className="text-sm font-bold text-slate-100 truncate">
            {payload.last_tx?.title || "未命名"}
          </span>
          <span className="text-base font-extrabold text-amber-400 font-mono mt-0.5">
            -{currency} {payload.last_tx?.amount || 0}
          </span>
        </div>

        {/* Donut Chart */}
        <div className="w-20 h-20 relative flex items-center justify-center">
          {chartData.length > 0 ? (
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={chartData}
                  cx="50%"
                  cy="50%"
                  innerRadius={24}
                  outerRadius={36}
                  paddingAngle={2}
                  dataKey="value"
                >
                  {chartData.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={entry.color} />
                  ))}
                </Pie>
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <div className="w-16 h-16 rounded-full border border-dashed border-slate-700 flex items-center justify-center text-[10px] text-slate-500">
              無分類
            </div>
          )}
        </div>
      </div>

      {/* Top 4 Categories Legends */}
      <div className="grid grid-cols-2 gap-1 text-[10px] bg-slate-800/60 rounded p-1.5 border border-slate-700/50">
        {(payload.top_categories || []).slice(0, 4).map((cat, i) => (
          <div key={i} className="flex items-center justify-between truncate pr-1">
            <div className="flex items-center gap-1 truncate">
              <span
                className="w-1.5 h-1.5 rounded-full shrink-0"
                style={{ backgroundColor: cat.color }}
              />
              <span className="truncate text-slate-300">{cat.name}</span>
            </div>
            <span className="font-mono text-slate-400 shrink-0 ml-1">
              {cat.pct}%
            </span>
          </div>
        ))}
      </div>
    </div>
  );
};
