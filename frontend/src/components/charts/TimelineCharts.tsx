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
  CartesianGrid,
} from "recharts";
import { PieChart as PieIcon, BarChart3 } from "lucide-react";
import type { TimelineCategoryStat } from "@/api/scheduler";
import { useAppStore } from "@/stores/useAppStore";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { getWarmChartTheme } from "@/components/common/warmChartTheme";

interface Props {
  stats: TimelineCategoryStat[];
}

export const TimelineCharts: React.FC<Props> = ({ stats }) => {
  const darkMode = useAppStore((s) => s.darkMode);
  const theme = getWarmChartTheme(darkMode);

  const chartData = stats.map((c, i) => ({
    name: c.category,
    minutes: c.total_minutes,
    count: c.count,
    pct: c.pct,
    color: theme.palette[i % theme.palette.length],
  }));

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
      <WarmInteractiveCard glowTone="sage" padding="md">
        <div className="flex flex-col justify-between h-full">
          <h2 className="text-sm font-extrabold text-[var(--wasat-text)] flex items-center gap-2">
            <PieIcon className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" />
            <span>分類耗時圓餅圖</span>
          </h2>
          <div className="w-full h-44 my-auto flex items-center justify-center">
            {chartData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={chartData}
                    cx="50%"
                    cy="50%"
                    innerRadius={40}
                    outerRadius={62}
                    paddingAngle={3}
                    dataKey="minutes"
                    stroke="none"
                  >
                    {chartData.map((entry, idx) => (
                      <Cell key={`c-${idx}`} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip
                    formatter={(val) => [`${Number(val) || 0} 分鐘`, "耗時"]}
                    contentStyle={theme.tooltipContentStyle}
                    itemStyle={theme.tooltipItemStyle}
                    labelStyle={theme.tooltipLabelStyle}
                  />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="text-xs text-[var(--wasat-text-muted)]">目前尚無耗時統計</div>
            )}
          </div>
        </div>
      </WarmInteractiveCard>

      <WarmInteractiveCard glowTone="terracotta" padding="md">
        <div className="flex flex-col justify-between h-full">
          <h2 className="text-sm font-extrabold text-[var(--wasat-text)] flex items-center gap-2">
            <BarChart3 className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
            <span>分類耗時柱狀圖 (分鐘)</span>
          </h2>
          <div className="w-full h-44 my-auto flex items-center justify-center">
            {chartData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 8, right: 8, left: -6, bottom: 2 }}>
                  <CartesianGrid strokeDasharray="3 4" vertical={false} stroke={theme.gridStroke} />
                  <XAxis
                    dataKey="name"
                    tick={{ fontSize: 11, fill: theme.tickFill }}
                    tickLine={false}
                    axisLine={false}
                  />
                  <YAxis
                    tick={{ fontSize: 11, fill: theme.tickFill }}
                    tickLine={false}
                    axisLine={false}
                    width={36}
                  />
                  <Tooltip
                    cursor={theme.barCursor}
                    formatter={(val) => [`${Number(val) || 0} 分鐘`, "耗時"]}
                    contentStyle={theme.tooltipContentStyle}
                    itemStyle={theme.tooltipItemStyle}
                    labelStyle={theme.tooltipLabelStyle}
                  />
                  <Bar dataKey="minutes" radius={[8, 8, 0, 0]} maxBarSize={42}>
                    {chartData.map((entry, idx) => (
                      <Cell key={`b-${idx}`} fill={entry.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="text-xs text-[var(--wasat-text-muted)]">目前尚無趨勢資料</div>
            )}
          </div>
        </div>
      </WarmInteractiveCard>
    </div>
  );
};
