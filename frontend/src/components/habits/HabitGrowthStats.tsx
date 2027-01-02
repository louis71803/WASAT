import React, { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { HabitGrowthStatsResponse } from "@/api/habitEntries";
import { getWarmChartTheme } from "@/components/common/warmChartTheme";
import { useAppStore } from "@/stores/useAppStore";

interface HabitGrowthStatsProps {
  stats: HabitGrowthStatsResponse;
  accentColor: string;
}

export const HabitGrowthStats: React.FC<HabitGrowthStatsProps> = ({
  stats,
  accentColor,
}) => {
  const darkMode = useAppStore((s) => s.darkMode);
  const theme = useMemo(() => getWarmChartTheme(darkMode), [darkMode]);
  const [selectedMetricKey, setSelectedMetricKey] = useState<string>(
    () => stats.metric_series[0]?.key ?? ""
  );

  const activeSeries = useMemo(
    () =>
      stats.metric_series.find((s) => s.key === selectedMetricKey) ??
      stats.metric_series[0] ??
      null,
    [stats.metric_series, selectedMetricKey]
  );

  return (
    <div className="space-y-4 text-xs">
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
        <div className="p-3 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35">
          <span className="text-[11px] text-[var(--wasat-text-muted)] block">累計總進度</span>
          <span className="text-base font-extrabold font-mono text-[var(--wasat-text)]">
            {stats.total_progress} {stats.unit}
          </span>
        </div>
        <div className="p-3 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35">
          <span className="text-[11px] text-[var(--wasat-text-muted)] block">心得筆記筆數</span>
          <span className="text-base font-extrabold font-mono text-[#D97757] dark:text-[#E88D6D]">
            {stats.total_entries} 筆
          </span>
        </div>
        <div className="p-3 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35">
          <span className="text-[11px] text-[var(--wasat-text-muted)] block">累計活躍天數</span>
          <span className="text-base font-extrabold font-mono text-[#4F8A6E] dark:text-[#6EB08F]">
            {stats.active_days} 天
          </span>
        </div>
        <div className="p-3 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35">
          <span className="text-[11px] text-[var(--wasat-text-muted)] block">當前 / 最長連勝</span>
          <span className="text-base font-extrabold font-mono text-[#C98A3A] dark:text-[#E5AD61]">
            {stats.current_streak} / {stats.longest_streak}
          </span>
        </div>
      </div>

      <div className="p-3.5 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/20 space-y-2">
        <div className="flex items-center justify-between">
          <span className="font-extrabold text-[var(--wasat-text)]">
            近 8 週投入趨勢（{stats.unit}）
          </span>
          <span className="text-[11px] font-mono text-[var(--wasat-text-muted)]">
            總計 {stats.total_amount} {stats.unit}
          </span>
        </div>
        <div className="h-44 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={stats.weekly_trend} margin={{ top: 6, right: 8, left: -16, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={theme.gridStroke} vertical={false} />
              <XAxis
                dataKey="week_label"
                tick={{ fill: theme.tickFill, fontSize: 10 }}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                tick={{ fill: theme.tickFill, fontSize: 10 }}
                axisLine={false}
                tickLine={false}
                allowDecimals={false}
              />
              <Tooltip
                cursor={theme.barCursor}
                contentStyle={theme.tooltipContentStyle}
                itemStyle={theme.tooltipItemStyle}
                labelStyle={theme.tooltipLabelStyle}
                formatter={(val) => [`${val ?? 0} ${stats.unit}`, "當週累計"]}
              />
              <Bar dataKey="total_amount" fill={accentColor || "#4F8A6E"} radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {stats.metric_series.length > 0 && activeSeries ? (
        <div className="p-3.5 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/20 space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-extrabold text-[var(--wasat-text)]">
              指標成長曲線（自動偵測 metrics）
            </span>
            <div className="flex flex-wrap gap-1">
              {stats.metric_series.map((s) => (
                <button
                  key={s.key}
                  type="button"
                  onClick={() => setSelectedMetricKey(s.key)}
                  className={`px-2 py-0.5 rounded-lg font-mono text-[11px] font-bold transition ${
                    activeSeries.key === s.key
                      ? "bg-[#D97757] text-white"
                      : "bg-[var(--wasat-surface)] border border-[var(--wasat-border)] text-[var(--wasat-text-muted)]"
                  }`}
                >
                  {s.key}
                </button>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap gap-3 text-[11px] font-mono text-[var(--wasat-text-muted)]">
            <span>最新：<strong className="text-[var(--wasat-text)]">{activeSeries.latest_value}</strong></span>
            <span>最高：<strong className="text-[#4F8A6E] dark:text-[#6EB08F]">{activeSeries.max_value}</strong></span>
            <span>最低：<strong className="text-[var(--wasat-text)]">{activeSeries.min_value}</strong></span>
          </div>

          <div className="h-44 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={activeSeries.points} margin={{ top: 6, right: 12, left: -16, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={theme.gridStroke} vertical={false} />
                <XAxis
                  dataKey="date"
                  tickFormatter={(d: string) => d.slice(5)}
                  tick={{ fill: theme.tickFill, fontSize: 10 }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  tick={{ fill: theme.tickFill, fontSize: 10 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  contentStyle={theme.tooltipContentStyle}
                  itemStyle={theme.tooltipItemStyle}
                  labelStyle={theme.tooltipLabelStyle}
                  formatter={(val) => [String(val ?? ""), activeSeries.key]}
                />
                <Line
                  type="monotone"
                  dataKey="value"
                  stroke="#D97757"
                  strokeWidth={2.5}
                  dot={{ r: 3.5, fill: "#D97757" }}
                  activeDot={{ r: 5 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      ) : (
        <div className="p-4 rounded-2xl border border-dashed border-[var(--wasat-border)] text-center text-[11px] text-[var(--wasat-text-muted)]">
          尚未偵測到數值型自訂指標；在打卡或聊天中附帶如 <code className="font-mono">weight_kg</code>、<code className="font-mono">distance_km</code> 等數值即可自動繪製成長曲線。
        </div>
      )}
    </div>
  );
};
