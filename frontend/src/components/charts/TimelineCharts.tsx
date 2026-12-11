import React from "react";
import {
  PieChart,
  Pie,
  Cell,
  ResponsiveContainer,
  Tooltip,
  BarChart,
  Bar,
  XAxis,
  YAxis,
} from "recharts";
import { PieChart as PieIcon, BarChart3 } from "lucide-react";
import type { TimelineCategoryStat } from "@/api/scheduler";

const PALETTE = ["#F97316", "#3B82F6", "#A855F7", "#10B981", "#64748B"];

interface Props {
  stats: TimelineCategoryStat[];
}

export const TimelineCharts: React.FC<Props> = ({ stats }) => {
  const chartData = stats.map((c, i) => ({
    name: c.category,
    minutes: c.total_minutes,
    count: c.count,
    pct: c.pct,
    color: PALETTE[i % PALETTE.length],
  }));

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
      <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm flex flex-col justify-between">
        <h2 className="text-sm font-bold text-slate-900 dark:text-slate-100 flex items-center gap-2">
          <PieIcon className="w-4 h-4 text-emerald-500" />
          分類耗時圓餅圖
        </h2>
        <div className="w-full h-40 my-auto flex items-center justify-center">
          {chartData.length > 0 ? (
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={chartData}
                  cx="50%"
                  cy="50%"
                  innerRadius={38}
                  outerRadius={60}
                  paddingAngle={3}
                  dataKey="minutes"
                >
                  {chartData.map((entry, idx) => (
                    <Cell key={`c-${idx}`} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip formatter={(val) => `${Number(val) || 0} 分鐘`} />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <div className="text-xs text-slate-400">目前尚無耗時統計</div>
          )}
        </div>
      </div>

      <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm flex flex-col justify-between">
        <h2 className="text-sm font-bold text-slate-900 dark:text-slate-100 flex items-center gap-2">
          <BarChart3 className="w-4 h-4 text-indigo-500" />
          分類耗時柱狀圖 (分鐘)
        </h2>
        <div className="w-full h-40 my-auto flex items-center justify-center">
          {chartData.length > 0 ? (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 10 }} width={30} />
                <Tooltip formatter={(val) => `${Number(val) || 0} 分鐘`} />
                <Bar dataKey="minutes" fill="#6366F1" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="text-xs text-slate-400">目前尚無趨勢資料</div>
          )}
        </div>
      </div>
    </div>
  );
};
