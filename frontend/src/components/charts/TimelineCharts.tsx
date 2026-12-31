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
import { formatScheduleCategory } from "@/utils/scheduleCategories";

interface Props {
  stats: TimelineCategoryStat[];
}

interface ChartDatum {
  name: string;
  minutes: number;
  count: number;
  pct: number;
  color: string;
  topTitles: string[];
}

interface TooltipPayloadEntry {
  payload?: ChartDatum;
}

interface CategoryTooltipProps {
  active?: boolean;
  payload?: TooltipPayloadEntry[];
  darkMode: boolean;
}

const CategoryBreakdownTooltip: React.FC<CategoryTooltipProps> = ({
  active,
  payload,
  darkMode,
}) => {
  const datum = payload?.[0]?.payload;
  if (!active || !datum) return null;

  return (
    <div
      className={`rounded-xl border px-3 py-2 shadow-lg max-w-[240px] ${
        darkMode
          ? "bg-[#211E1B]/95 backdrop-blur-md border-[#342F2A] text-[#F2ECE4]"
          : "bg-[#FFFDF9]/95 backdrop-blur-md border-[#E5DDD0] text-[#2C2621]"
      }`}
    >
      <div className="flex items-center gap-1.5 text-xs font-bold">
        <span
          className="w-2 h-2 rounded-full shrink-0"
          style={{ backgroundColor: datum.color }}
        />
        <span className="truncate">{datum.name}</span>
        <span className="font-mono text-[11px] font-semibold opacity-85 shrink-0">
          · {datum.minutes} 分鐘（{datum.pct}%）
        </span>
      </div>

      {datum.topTitles.length > 0 && (
        <ul className="mt-1.5 pt-1.5 border-t border-dashed border-[#DFD4C4]/70 dark:border-[#3A342E] space-y-0.5">
          {datum.topTitles.slice(0, 3).map((title, idx) => (
            <li
              key={`${idx}-${title}`}
              className="text-[11px] leading-snug text-[var(--wasat-text-muted)] truncate"
            >
              • {title}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
};

export const TimelineCharts: React.FC<Props> = ({ stats }) => {
  const darkMode = useAppStore((s) => s.darkMode);
  const theme = getWarmChartTheme(darkMode);

  const chartData: ChartDatum[] = stats.map((c, i) => ({
    name: formatScheduleCategory(c.category),
    minutes: c.total_minutes,
    count: c.count,
    pct: c.pct,
    color: theme.palette[i % theme.palette.length],
    topTitles: c.top_titles ?? [],
  }));

  return (
    <div data-tour-id="timeline-charts" className="grid grid-cols-1 sm:grid-cols-2 gap-4">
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
                  <Tooltip content={<CategoryBreakdownTooltip darkMode={darkMode} />} />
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
                    content={<CategoryBreakdownTooltip darkMode={darkMode} />}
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
