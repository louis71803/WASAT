import React from "react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceLine,
} from "recharts";
import type { CategorySummaryItem, DailySpendPoint } from "@/api/finance";
import { useAppStore } from "@/stores/useAppStore";

export type DashboardChartMode = "daily" | "cumulative" | "category";

interface Props {
  mode: DashboardChartMode;
  currency: string;
  dailySeries: DailySpendPoint[];
  categories: CategorySummaryItem[];
  monthBudget: number;
}

const WARM_BAR_COLORS = ["#D97757", "#4F8A6E", "#D49A4A", "#8D7B68"];

interface CustomTooltipProps {
  active?: boolean;
  payload?: ReadonlyArray<{ payload?: unknown }>;
}

function formatCompactTick(val: number): string {
  if (val >= 1_000_000) return `${(val / 1_000_000).toFixed(1)}M`;
  if (val >= 10_000) return `${Math.round(val / 1000)}k`;
  if (val >= 1_000) return `${(val / 1000).toFixed(1)}k`;
  return String(Math.round(val));
}

export const FinanceChartView: React.FC<Props> = ({
  mode,
  currency,
  dailySeries,
  categories,
  monthBudget,
}) => {
  const darkMode = useAppStore((s) => s.darkMode);
  const strokeColor = darkMode ? "#E88D6D" : "#D97757";
  const gridColor = darkMode ? "rgba(163, 152, 140, 0.14)" : "rgba(117, 107, 97, 0.14)";
  const tickColor = darkMode ? "#A3988C" : "#756B61";
  const budgetColor = darkMode ? "#6EB08F" : "#4F8A6E";

  if (mode === "category") {
    if (categories.length === 0) {
      return (
        <div className="h-[185px] 2xl:h-[215px] flex flex-col items-center justify-center text-xs text-[var(--wasat-text-muted)]">
          本月尚無 {currency} 分類支出紀錄。
        </div>
      );
    }

    const renderCategoryTip = ({ active, payload }: CustomTooltipProps) => {
      const item = payload?.[0]?.payload as CategorySummaryItem | undefined;
      if (!active || !item) return null;
      return (
        <div className="rounded-xl px-3 py-2 text-xs bg-[var(--wasat-surface)] border border-[var(--wasat-border)] shadow-lg">
          <div className="font-bold text-[var(--wasat-text)]">{item.name}</div>
          <div className="font-mono text-[var(--wasat-text-muted)] mt-0.5">
            {currency} {item.amount.toLocaleString()}（{item.pct}%）
          </div>
        </div>
      );
    };

    return (
      <div className="h-[185px] 2xl:h-[215px] w-full flex flex-col justify-center">
        <div className="flex-1 min-h-0 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={categories}
              layout="vertical"
              margin={{ top: 6, right: 18, left: 6, bottom: 6 }}
              barCategoryGap="24%"
            >
              <CartesianGrid strokeDasharray="3 4" horizontal={false} stroke={gridColor} />
              <XAxis
                type="number"
                tick={{ fontSize: 11, fill: tickColor }}
                tickLine={false}
                axisLine={false}
                tickFormatter={formatCompactTick}
              />
              <YAxis
                type="category"
                dataKey="name"
                width={66}
                tick={{ fontSize: 12, fill: tickColor, fontWeight: 600 }}
                tickLine={false}
                axisLine={false}
              />
              <Tooltip
                cursor={{ fill: darkMode ? "rgba(255,255,255,0.04)" : "rgba(44,38,33,0.04)" }}
                content={renderCategoryTip}
              />
              <Bar dataKey="amount" radius={[0, 8, 8, 0]} maxBarSize={26}>
                {categories.map((entry, idx) => (
                  <Cell
                    key={entry.name}
                    fill={WARM_BAR_COLORS[idx % WARM_BAR_COLORS.length]}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-1 pt-1 text-[11px]">
          {categories.map((cat, idx) => (
            <div key={cat.name} className="flex items-center gap-1.5">
              <span
                className="w-2.5 h-2.5 rounded-full shrink-0"
                style={{ backgroundColor: WARM_BAR_COLORS[idx % WARM_BAR_COLORS.length] }}
              />
              <span className="font-semibold text-[var(--wasat-text)]">{cat.name}</span>
              <span className="font-mono text-[var(--wasat-text-muted)]">
                {currency} {cat.amount.toLocaleString()} ({cat.pct}%)
              </span>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (dailySeries.length === 0) {
    return (
      <div className="h-[185px] 2xl:h-[215px] flex flex-col items-center justify-center text-xs text-[var(--wasat-text-muted)]">
        尚無本月 {currency} 開銷時間序列資料。
      </div>
    );
  }

  const isCumulative = mode === "cumulative";
  const dataKey = isCumulative ? "cumulative_spent" : "daily_spent";
  const gradientId = isCumulative ? "wasatCumGrad" : "wasatDailyGrad";

  const renderSeriesTip = ({ active, payload }: CustomTooltipProps) => {
    const pt = payload?.[0]?.payload as DailySpendPoint | undefined;
    if (!active || !pt) return null;
    return (
      <div className="rounded-xl px-3 py-2 text-xs bg-[var(--wasat-surface)] border border-[var(--wasat-border)] shadow-lg space-y-0.5">
        <div className="font-mono font-bold text-[var(--wasat-text)]">{pt.date}</div>
        {pt.is_future ? (
          <div className="text-[var(--wasat-text-muted)]">尚未到來日期</div>
        ) : (
          <>
            <div className="font-mono text-[#D97757] dark:text-[#E88D6D] font-bold">
              {isCumulative ? "本月累計" : "當日支出"}：{currency}{" "}
              {(isCumulative ? pt.cumulative_spent ?? 0 : pt.daily_spent).toLocaleString()}
            </div>
            <div className="text-[11px] text-[var(--wasat-text-muted)]">
              當日交易 {pt.tx_count} 筆
              {isCumulative ? ` · 當日 ${currency} ${pt.daily_spent.toLocaleString()}` : ""}
            </div>
          </>
        )}
      </div>
    );
  };

  return (
    <div className="h-[185px] 2xl:h-[215px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={dailySeries} margin={{ top: 8, right: 10, left: 0, bottom: 2 }}>
          <defs>
            <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={strokeColor} stopOpacity={darkMode ? 0.36 : 0.3} />
              <stop offset="100%" stopColor={strokeColor} stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 4" vertical={false} stroke={gridColor} />
          <XAxis
            dataKey="day"
            tick={{ fontSize: 11, fill: tickColor }}
            tickLine={false}
            axisLine={false}
            interval="preserveStartEnd"
            minTickGap={18}
            tickFormatter={(d: number) => `${d}日`}
          />
          <YAxis
            tick={{ fontSize: 11, fill: tickColor }}
            tickLine={false}
            axisLine={false}
            width={48}
            tickFormatter={formatCompactTick}
          />
          <Tooltip content={renderSeriesTip} />
          {isCumulative && monthBudget > 0 && (
            <ReferenceLine
              y={monthBudget}
              stroke={budgetColor}
              strokeDasharray="5 4"
              strokeWidth={1.6}
              label={{
                value: `預算上限 ${monthBudget.toLocaleString()}`,
                position: "insideTopRight",
                fill: budgetColor,
                fontSize: 11,
                fontWeight: 700,
              }}
            />
          )}
          <Area
            type="monotone"
            dataKey={dataKey}
            stroke={strokeColor}
            strokeWidth={2.2}
            fill={`url(#${gradientId})`}
            connectNulls={false}
            activeDot={{ r: 4.5, strokeWidth: 2, stroke: darkMode ? "#211E1B" : "#FFFDF9", fill: strokeColor }}
            dot={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
};
