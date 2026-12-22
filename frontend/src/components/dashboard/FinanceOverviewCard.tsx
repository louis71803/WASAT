import React, { useState } from "react";
import { TrendingUp, ExternalLink, Wallet, TrendingDown, ShieldAlert } from "lucide-react";
import type { FinanceSummaryResponse } from "@/api/finance";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import {
  FinanceChartView,
  type DashboardChartMode,
} from "@/components/dashboard/FinanceChartView";

interface Props {
  currency: string;
  currencies: string[];
  summary: FinanceSummaryResponse | null;
  fireflyBaseUrl: string;
  onCurrencyChange: (currency: string) => void;
}

const CHART_MODE_KEY = "wasat_dashboard_chart_mode";

function readInitialChartMode(): DashboardChartMode {
  try {
    const saved = localStorage.getItem(CHART_MODE_KEY);
    if (saved === "daily" || saved === "cumulative" || saved === "category") {
      return saved;
    }
  } catch {
    // ignore storage failures
  }
  return "daily";
}

const MODE_OPTIONS: ReadonlyArray<{ id: DashboardChartMode; label: string }> = [
  { id: "daily", label: "每日" },
  { id: "cumulative", label: "累計" },
  { id: "category", label: "分類" },
];

export const FinanceOverviewCard: React.FC<Props> = ({
  currency,
  currencies,
  summary,
  fireflyBaseUrl,
  onCurrencyChange,
}) => {
  const [chartMode, setChartMode] = useState<DashboardChartMode>(readInitialChartMode);

  const handleSelectMode = (next: DashboardChartMode) => {
    setChartMode(next);
    try {
      localStorage.setItem(CHART_MODE_KEY, next);
    } catch {
      // ignore storage failures
    }
  };

  const todaySpent = summary?.today_spent ?? 0;
  const monthSpent = summary?.month_spent ?? 0;
  const monthBudget = summary?.month_budget ?? 0;
  const monthRemaining = summary?.month_remaining ?? 0;

  const remainingRatio = monthBudget > 0 ? monthRemaining / monthBudget : null;
  const remainingTone =
    remainingRatio === null
      ? "text-[var(--wasat-text)]"
      : monthRemaining <= 0
      ? "text-rose-600 dark:text-rose-400"
      : remainingRatio <= 0.25
      ? "text-amber-600 dark:text-amber-400"
      : "text-[#4F8A6E] dark:text-[#6EB08F]";

  const remainingHint =
    monthBudget <= 0
      ? "尚未設定本月預算"
      : monthRemaining < 0
      ? "已超支，請留意開銷"
      : remainingRatio !== null && remainingRatio <= 0.25
      ? "接近預算上限"
      : "預算控管良好";

  return (
    <WarmInteractiveCard glowTone="terracotta" padding="md">
      <div className="space-y-3">
        {/* Top Control Row */}
        <div className="flex flex-wrap items-center justify-between gap-2.5">
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="text-sm font-extrabold tracking-tight flex items-center gap-2 text-[var(--wasat-text)]">
              <TrendingUp className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
              <span>本月財務總覽</span>
            </h2>

            <div
              role="tablist"
              aria-label="財務圖表檢視切換"
              className="inline-flex items-center gap-0.5 p-1 rounded-xl bg-[var(--wasat-surface-muted)] border border-[var(--wasat-border)] text-xs font-bold"
            >
              {MODE_OPTIONS.map((opt) => {
                const active = chartMode === opt.id;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    onClick={() => handleSelectMode(opt.id)}
                    className={`px-3 py-1 rounded-lg transition-all ${
                      active
                        ? "bg-[var(--wasat-surface)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                        : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
                    }`}
                  >
                    {opt.label}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {currencies.length <= 4 ? (
              <div className="inline-flex items-center gap-0.5 p-1 rounded-xl bg-[var(--wasat-surface-muted)] border border-[var(--wasat-border)]">
                {currencies.map((c) => (
                  <button
                    key={c}
                    type="button"
                    onClick={() => onCurrencyChange(c)}
                    className={`px-2.5 py-1 rounded-lg text-[11px] font-bold font-mono transition-all ${
                      currency === c
                        ? "bg-[var(--wasat-surface)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                        : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
                    }`}
                  >
                    {c}
                  </button>
                ))}
              </div>
            ) : (
              <select
                aria-label="切換幣別"
                value={currency}
                onChange={(e) => onCurrencyChange(e.target.value)}
                className="px-2.5 py-1.5 rounded-xl text-xs font-bold font-mono bg-[var(--wasat-surface-muted)] border border-[var(--wasat-border)] text-[var(--wasat-text)]"
              >
                {currencies.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            )}

            <a
              href={`${fireflyBaseUrl}/accounts/asset`}
              target="_blank"
              rel="noreferrer"
              className="px-2.5 py-1.5 rounded-xl text-[11px] font-semibold border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/70 hover:bg-[var(--wasat-accent-soft)] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] transition-colors inline-flex items-center gap-1"
            >
              <span>Firefly 帳戶</span>
              <ExternalLink className="w-3 h-3" />
            </a>
            <a
              href={`${fireflyBaseUrl}/budgets`}
              target="_blank"
              rel="noreferrer"
              className="px-2.5 py-1.5 rounded-xl text-[11px] font-semibold border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/70 hover:bg-[var(--wasat-accent-soft)] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] transition-colors inline-flex items-center gap-1"
            >
              <span>預算設定</span>
              <ExternalLink className="w-3 h-3" />
            </a>
          </div>
        </div>

        {/* Main Chart Area */}
        <FinanceChartView
          mode={chartMode}
          currency={currency}
          dailySeries={summary?.daily_series ?? []}
          categories={summary?.top_categories ?? []}
          monthBudget={monthBudget}
        />

        {/* Embedded Bottom 3-KPI Strip */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-3 mt-2.5 border-t border-dashed border-[var(--wasat-border)]">
          <div className="space-y-0.5">
            <div className="flex items-center justify-between text-xs text-[var(--wasat-text-muted)] font-medium">
              <span>本日開銷 ({currency})</span>
              <TrendingDown className="w-3.5 h-3.5 text-amber-500" />
            </div>
            <div className="text-xl 2xl:text-2xl font-extrabold font-mono text-[var(--wasat-text)]">
              {todaySpent.toLocaleString()}
            </div>
            <div className="text-[11px] text-[var(--wasat-text-muted)]">單一幣別即時統計</div>
          </div>

          <div className="space-y-0.5 sm:border-l sm:border-dashed sm:border-[var(--wasat-border)] sm:pl-4">
            <div className="flex items-center justify-between text-xs text-[var(--wasat-text-muted)] font-medium">
              <span>本月總開銷 ({currency})</span>
              <Wallet className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
            </div>
            <div className="text-xl 2xl:text-2xl font-extrabold font-mono text-[var(--wasat-text)]">
              {monthSpent.toLocaleString()}
            </div>
            <div className="text-[11px] text-[var(--wasat-text-muted)]">
              預算參考 {monthBudget.toLocaleString()}
            </div>
          </div>

          <div className="space-y-0.5 sm:border-l sm:border-dashed sm:border-[var(--wasat-border)] sm:pl-4">
            <div className="flex items-center justify-between text-xs text-[var(--wasat-text-muted)] font-medium">
              <span>預算剩餘額度</span>
              <ShieldAlert className={`w-3.5 h-3.5 ${remainingTone}`} />
            </div>
            <div className={`text-xl 2xl:text-2xl font-extrabold font-mono ${remainingTone}`}>
              {monthRemaining.toLocaleString()}
            </div>
            <div className="text-[11px] text-[var(--wasat-text-muted)]">{remainingHint}</div>
          </div>
        </div>
      </div>
    </WarmInteractiveCard>
  );
};
