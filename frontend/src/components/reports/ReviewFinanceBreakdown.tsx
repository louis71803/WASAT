import React from "react";
import { Layers, TrendingUp } from "lucide-react";
import type { InvestmentAccountValuation } from "@/api/investments";

export interface ActiveCurrencyItem {
  currency: string;
  total_spent: number;
  total_income: number;
  net_savings: number;
  change_vs_last_month_pct?: number | null;
  is_low_base_comparison?: boolean;
  change_vs_last_month_note?: string | null;
}

interface ReviewFinanceBreakdownProps {
  baseCurrency: string;
  currencyStats: ActiveCurrencyItem[];
  topCategoriesBase: Array<{ name: string; amount: number; pct: number }>;
  investments: InvestmentAccountValuation[];
}

export const ReviewFinanceBreakdown: React.FC<ReviewFinanceBreakdownProps> = ({
  baseCurrency,
  currencyStats,
  topCategoriesBase,
  investments,
}) => {
  const snapshotBadge = (status: InvestmentAccountValuation["snapshot_status"]) => {
    if (status === "exact") return "精確快照";
    if (status === "carried_forward") return "沿用前月";
    return "尚未填市值";
  };

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {currencyStats.length > 0 && (
          <div className="p-3.5 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 space-y-2.5">
            <div className="text-xs font-bold text-[var(--wasat-text)]">各活躍幣別原幣明細</div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              {currencyStats.map((c) => (
                <div
                  key={c.currency}
                  className="p-3 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] space-y-1.5 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-extrabold font-mono text-[var(--wasat-text)]">{c.currency}</span>
                    {c.is_low_base_comparison && c.change_vs_last_month_note ? (
                      <span className="text-[10px] px-1.5 py-0.5 rounded-md bg-amber-500/15 text-amber-800 dark:text-amber-300 font-semibold">
                        {c.change_vs_last_month_note}
                      </span>
                    ) : c.change_vs_last_month_pct !== null && c.change_vs_last_month_pct !== undefined ? (
                      <span
                        className={`text-[10px] px-1.5 py-0.5 rounded-md font-mono font-bold ${
                          c.change_vs_last_month_pct > 0
                            ? "bg-[#D97757]/15 text-[#C46344] dark:text-[#E88D6D]"
                            : "bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F]"
                        }`}
                      >
                        較上月 {c.change_vs_last_month_pct > 0 ? `+${c.change_vs_last_month_pct}` : c.change_vs_last_month_pct}%
                      </span>
                    ) : null}
                  </div>
                  <div className="grid grid-cols-3 gap-1 font-mono text-[11px]">
                    <div>
                      <span className="text-[10px] text-[var(--wasat-text-muted)] block">支出</span>
                      <span className="font-bold text-[#D97757] dark:text-[#E88D6D]">{c.total_spent.toLocaleString()}</span>
                    </div>
                    <div>
                      <span className="text-[10px] text-[var(--wasat-text-muted)] block">收入</span>
                      <span className="font-bold text-[#4F8A6E] dark:text-[#6EB08F]">{c.total_income.toLocaleString()}</span>
                    </div>
                    <div>
                      <span className="text-[10px] text-[var(--wasat-text-muted)] block">結餘</span>
                      <span className="font-bold text-[var(--wasat-text)]">{c.net_savings.toLocaleString()}</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {topCategoriesBase.length > 0 && (
          <div className="p-3.5 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 space-y-2.5">
            <div className="flex items-center gap-1.5 text-xs font-bold text-[var(--wasat-text)]">
              <Layers className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
              <span>前五大支出分類（折合 {baseCurrency}）</span>
            </div>
            <div className="space-y-2">
              {topCategoriesBase.map((cat) => (
                <div key={cat.name} className="space-y-1 text-xs">
                  <div className="flex justify-between">
                    <span className="font-semibold text-[var(--wasat-text)] truncate">{cat.name}</span>
                    <span className="font-mono text-[11px] text-[var(--wasat-text-muted)]">
                      {cat.amount.toLocaleString()} {baseCurrency} ({cat.pct}%)
                    </span>
                  </div>
                  <div className="w-full h-2 rounded-full bg-[var(--wasat-border)]/70 overflow-hidden">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-[#D97757] to-[#D4954A]"
                      style={{ width: `${Math.min(100, Math.max(4, cat.pct))}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {investments.length > 0 && (
        <div className="p-3.5 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-bold text-[var(--wasat-text)]">
            <TrendingUp className="w-3.5 h-3.5 text-[#4F8A6E] dark:text-[#6EB08F]" />
            <span>多帳戶投資未實現損益總覽</span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2.5">
            {investments.map((inv) => (
              <div
                key={inv.account_id}
                className="p-2.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] text-xs space-y-1"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-[var(--wasat-text)] truncate">{inv.name}</span>
                  <span className="text-[10px] px-1.5 py-0.5 rounded-md bg-[var(--wasat-surface-muted)] text-[var(--wasat-text-muted)] font-semibold">
                    {snapshotBadge(inv.snapshot_status)}
                  </span>
                </div>
                <div className="flex justify-between font-mono text-[11px] text-[var(--wasat-text-muted)]">
                  <span>本金 {inv.cost_basis_effective !== null ? inv.cost_basis_effective.toLocaleString() : "—"}</span>
                  <span>市值 {inv.market_value !== null ? inv.market_value.toLocaleString() : "—"} {inv.currency}</span>
                </div>
                {inv.unrealized_pnl !== null && (
                  <div
                    className={`font-mono text-[11px] font-bold ${
                      inv.unrealized_pnl >= 0
                        ? "text-[#D97757] dark:text-[#E88D6D]"
                        : "text-[#4F8A6E] dark:text-[#6EB08F]"
                    }`}
                  >
                    損益 {inv.unrealized_pnl >= 0 ? "+" : ""}
                    {inv.unrealized_pnl.toLocaleString()} {inv.currency}
                    {inv.roi_pct !== null ? ` (${inv.roi_pct >= 0 ? "+" : ""}${inv.roi_pct}%)` : ""}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
