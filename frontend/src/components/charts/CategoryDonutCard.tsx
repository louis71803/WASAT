import React from "react";
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip } from "recharts";
import { PieChart as PieIcon } from "lucide-react";
import type { CategorySummaryItem } from "@/api/finance";

interface Props {
  currency: string;
  categories: CategorySummaryItem[];
}

export const CategoryDonutCard: React.FC<Props> = ({ currency, categories }) => {
  const pieData = categories.map((c) => ({
    name: c.name,
    value: c.amount,
    color: c.color,
  }));

  return (
    <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm flex flex-col justify-between">
      <h2 className="text-sm font-bold text-slate-900 dark:text-slate-100 flex items-center gap-2">
        <PieIcon className="w-4 h-4 text-emerald-500" />
        開銷分類佔比 (前四大)
      </h2>

      <div className="w-full h-44 my-auto relative flex items-center justify-center">
        {pieData.length > 0 ? (
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={pieData}
                cx="50%"
                cy="50%"
                innerRadius={45}
                outerRadius={68}
                paddingAngle={3}
                dataKey="value"
              >
                {pieData.map((entry, index) => (
                  <Cell key={`cell-${index}`} fill={entry.color} />
                ))}
              </Pie>
              <Tooltip formatter={(val) => `${currency} ${Number(val) || 0}`} />
            </PieChart>
          </ResponsiveContainer>
        ) : (
          <div className="text-xs text-slate-400">目前尚無分類支出</div>
        )}
      </div>

      <div className="grid grid-cols-2 gap-2 text-xs pt-2 border-t border-slate-100 dark:border-slate-800">
        {categories.map((cat) => (
          <div key={cat.name} className="flex items-center justify-between">
            <div className="flex items-center gap-1.5 truncate">
              <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: cat.color }} />
              <span className="truncate text-slate-600 dark:text-slate-300">{cat.name}</span>
            </div>
            <span className="font-mono text-slate-400">{cat.pct}%</span>
          </div>
        ))}
      </div>
    </div>
  );
};
