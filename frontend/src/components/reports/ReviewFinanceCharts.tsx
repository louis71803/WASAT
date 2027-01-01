import React, { useMemo, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertTriangle, Briefcase, Wallet } from "lucide-react";
import type {
  ConsolidatedFinanceOverview,
  InvestmentAccountValuation,
  MonthlyTrendPoint,
} from "@/api/investments";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { getWarmChartTheme } from "@/components/common/warmChartTheme";
import {
  ReviewFinanceBreakdown,
  type ActiveCurrencyItem,
} from "@/components/reports/ReviewFinanceBreakdown";
import { useAppStore } from "@/stores/useAppStore";

interface ReviewFinanceChartsProps {
  title: string;
  fireflyAvailable: boolean;
  consolidated: ConsolidatedFinanceOverview | null;
  trendSeries: MonthlyTrendPoint[];
  currencyStats: ActiveCurrencyItem[];
  topCategoriesBase: Array<{ name: string; amount: number; pct: number }>;
  investments: InvestmentAccountValuation[];
  onOpenInvestments: () => void;
}

export const ReviewFinanceCharts: React.FC<ReviewFinanceChartsProps> = ({
  title,
  fireflyAvailable,
  consolidated,
  trendSeries,
  currencyStats,
  topCategoriesBase,
  investments,
  onOpenInvestments,
}) => {
  const darkMode = useAppStore((s) => s.darkMode);
  const [includeInvestments, setIncludeInvestments] = useState(true);
  const theme = useMemo(() => getWarmChartTheme(darkMode), [darkMode]);

  const base = consolidated?.base_currency ?? "TWD";
  const incomeStroke = darkMode ? "#6EB08F" : "#4F8A6E";
  const spentStroke = darkMode ? "#E88D6D" : "#D97757";
  const amberStroke = darkMode ? "#E0A95C" : "#D4954A";

  const chartData = useMemo(
    () =>
      trendSeries.map((pt) => ({
        ...pt,
        label: pt.month.slice(5),
      })),
    [trendSeries]
  );

  const fxRefs = consolidated?.fx_reference_rates ?? {};
  const fxSummaryText = Object.entries(fxRefs)
    .slice(0, 4)
    .map(([code, rate]) => `1 ${code} ≈ ${rate.toFixed(2)} ${base}`)
    .join(" · ");

  const displayedNetWorth = includeInvestments
    ? consolidated?.total_net_worth_base ?? 0
    : consolidated?.firefly_net_worth_base ?? 0;

  return (
    <WarmInteractiveCard glowTone="terracotta" padding="md">
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 font-extrabold text-sm text-[var(--wasat-text)]">
            <Wallet className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
            <span>{title}</span>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <div className="flex items-center gap-0.5 p-0.5 rounded-xl bg-[var(--wasat-surface-muted)] border border-[var(--wasat-border)] text-[11px] font-bold">
              <button
                type="button"
                onClick={() => setIncludeInvestments(true)}
                className={`px-2.5 py-1 rounded-lg transition ${
                  includeInvestments
                    ? "bg-[var(--wasat-surface)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                    : "text-[var(--wasat-text-muted)]"
                }`}
              >
                含投資總淨資產
              </button>
              <button
                type="button"
                onClick={() => setIncludeInvestments(false)}
                className={`px-2.5 py-1 rounded-lg transition ${
                  !includeInvestments
                    ? "bg-[var(--wasat-surface)] text-[#4F8A6E] dark:text-[#6EB08F] shadow-sm"
                    : "text-[var(--wasat-text-muted)]"
                }`}
              >
                僅 Firefly 帳面
              </button>
            </div>

            <button
              type="button"
              onClick={onOpenInvestments}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:bg-[var(--wasat-surface-muted)] font-bold text-[var(--wasat-text)] transition"
            >
              <Briefcase className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
              <span>管理投資市值 / 匯率</span>
            </button>
          </div>
        </div>

        {!fireflyAvailable || !consolidated ? (
          <div className="p-6 rounded-2xl border border-dashed border-[var(--wasat-border)] text-center text-xs text-[var(--wasat-text-muted)]">
            Firefly III 目前未連線或該區間尚無帳務資料；設定連線後即可自動繪製收支與總淨資產曲線。
          </div>
        ) : (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
              <div className="p-3 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/40">
                <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)] block">
                  {includeInvestments ? "期末總淨資產" : "Firefly 帳面淨資產"}
                </span>
                <span className="text-lg font-extrabold font-mono text-[var(--wasat-text)] mt-0.5 block">
                  {displayedNetWorth.toLocaleString()} <span className="text-[11px] font-normal">{base}</span>
                </span>
                {consolidated.investment_delta_base !== 0 && (
                  <span className="text-[10px] font-mono text-[#D97757] dark:text-[#E88D6D]">
                    投資淨增量 {consolidated.investment_delta_base >= 0 ? "+" : ""}
                    {consolidated.investment_delta_base.toLocaleString()}
                  </span>
                )}
              </div>

              <div className="p-3 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/40">
                <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)] block">整合總收入</span>
                <span className="text-lg font-extrabold font-mono text-[#4F8A6E] dark:text-[#6EB08F] mt-0.5 block">
                  {consolidated.total_income_base.toLocaleString()} <span className="text-[11px] font-normal">{base}</span>
                </span>
              </div>

              <div className="p-3 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/40">
                <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)] block">整合總支出</span>
                <span className="text-lg font-extrabold font-mono text-[#D97757] dark:text-[#E88D6D] mt-0.5 block">
                  {consolidated.total_spent_base.toLocaleString()} <span className="text-[11px] font-normal">{base}</span>
                </span>
              </div>

              <div className="p-3 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/40">
                <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)] block">淨結餘 / 儲蓄率</span>
                <span className="text-lg font-extrabold font-mono text-[var(--wasat-text)] mt-0.5 block">
                  {consolidated.net_savings_base.toLocaleString()} <span className="text-[11px] font-normal">{base}</span>
                </span>
                {consolidated.savings_rate_pct !== null && (
                  <span className="text-[10px] font-mono text-[#4F8A6E] dark:text-[#6EB08F]">
                    儲蓄率 {consolidated.savings_rate_pct}%
                  </span>
                )}
              </div>
            </div>

            {fxSummaryText && (
              <div className="text-[11px] text-[var(--wasat-text-muted)] font-mono px-1">
                匯率參考：{fxSummaryText}
                {consolidated.fx_fetched_at ? `（更新於 ${consolidated.fx_fetched_at.slice(0, 10)}）` : ""}
              </div>
            )}

            {consolidated.unconverted_currencies.length > 0 && (
              <div className="flex items-center gap-2 p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/25 text-[11px] text-amber-800 dark:text-amber-300">
                <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                <span>
                  尚有 {consolidated.unconverted_currencies.join("、")} 查無參考匯率尚未折合，可點擊「管理投資市值 / 匯率」手動補填。
                </span>
              </div>
            )}

            {chartData.length > 0 && (
              <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
                <div className="p-3.5 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/25 space-y-2">
                  <div className="text-xs font-bold text-[var(--wasat-text)]">收支對比走勢（{base}）</div>
                  <div className="h-56 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <ComposedChart data={chartData} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke={theme.gridStroke} />
                        <XAxis dataKey="label" tick={{ fill: theme.tickFill, fontSize: 11 }} />
                        <YAxis tick={{ fill: theme.tickFill, fontSize: 11 }} width={58} />
                        <Tooltip
                          contentStyle={theme.tooltipContentStyle}
                          itemStyle={theme.tooltipItemStyle}
                          labelStyle={theme.tooltipLabelStyle}
                          labelFormatter={(val) => `${String(val)} 月`}
                        />
                        <Bar dataKey="income_base" name="總收入" fill={incomeStroke} fillOpacity={0.78} radius={[6, 6, 0, 0]} />
                        <Line type="monotone" dataKey="spent_base" name="總支出" stroke={spentStroke} strokeWidth={2.5} dot={{ r: 3 }} />
                        <Line type="monotone" dataKey="net_savings_base" name="淨結餘" stroke={amberStroke} strokeWidth={1.8} strokeDasharray="4 4" dot={false} />
                      </ComposedChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="p-3.5 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/25 space-y-2">
                  <div className="text-xs font-bold text-[var(--wasat-text)]">總淨資產變化曲線（{base}）</div>
                  <div className="h-56 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={chartData} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke={theme.gridStroke} />
                        <XAxis dataKey="label" tick={{ fill: theme.tickFill, fontSize: 11 }} />
                        <YAxis tick={{ fill: theme.tickFill, fontSize: 11 }} width={58} />
                        <Tooltip
                          contentStyle={theme.tooltipContentStyle}
                          itemStyle={theme.tooltipItemStyle}
                          labelStyle={theme.tooltipLabelStyle}
                          labelFormatter={(val) => `${String(val)} 月`}
                        />
                        <Area
                          type="monotone"
                          dataKey={includeInvestments ? "total_net_worth_base" : "firefly_net_worth_base"}
                          name={includeInvestments ? "含投資總淨資產" : "Firefly 帳面淨資產"}
                          stroke={spentStroke}
                          fill={spentStroke}
                          fillOpacity={0.18}
                          strokeWidth={2.5}
                        />
                        {includeInvestments && (
                          <Line
                            type="monotone"
                            dataKey="firefly_net_worth_base"
                            name="Firefly 帳面淨資產"
                            stroke={incomeStroke}
                            strokeWidth={2}
                            strokeDasharray="5 4"
                            dot={false}
                          />
                        )}
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>
            )}

            <ReviewFinanceBreakdown
              baseCurrency={base}
              currencyStats={currencyStats}
              topCategoriesBase={topCategoriesBase}
              investments={investments}
            />
          </>
        )}
      </div>
    </WarmInteractiveCard>
  );
};
