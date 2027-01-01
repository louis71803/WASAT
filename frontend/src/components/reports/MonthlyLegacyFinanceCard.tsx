import React from "react";
import { RefreshCw, Wallet } from "lucide-react";
import type { ReportCurrencyStat } from "@/api/reports";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";

interface MonthlyLegacyFinanceCardProps {
  month: string;
  stats: ReportCurrencyStat[];
  upgrading: boolean;
  onUpgrade: () => void;
}

export const MonthlyLegacyFinanceCard: React.FC<MonthlyLegacyFinanceCardProps> = ({
  month,
  stats,
  upgrading,
  onUpgrade,
}) => {
  const activeStats = stats.filter(
    (s) => !(s.total_spent === 0 && s.total_income === 0 && s.net_savings === 0)
  );

  return (
    <WarmInteractiveCard glowTone="terracotta" padding="md">
      <div className="space-y-3 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 font-extrabold text-sm text-[var(--wasat-text)]">
            <Wallet className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
            <span>{month} 財務收支摘要（舊版快照）</span>
          </div>

          <button
            type="button"
            onClick={onUpgrade}
            disabled={upgrading}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white font-bold shadow-sm disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${upgrading ? "animate-spin" : ""}`} />
            <span>升級載入近 6 月對比線圖與總淨資產</span>
          </button>
        </div>

        <p className="text-[11px] text-[var(--wasat-text-muted)]">
          此為升級前產生的歷史月報快照；點擊右上按鈕即可重新計算近 6 個月收支／淨資產線圖與匯率折合總覽（絕不覆蓋手寫筆記）。
        </p>

        {activeStats.length > 0 && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
            {activeStats.map((f) => {
              const pct = f.change_vs_last_month_pct;
              const isHuge =
                f.is_low_base_comparison || (pct !== null && pct !== undefined && Math.abs(pct) >= 300);
              return (
                <div
                  key={f.currency}
                  className="p-3 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 space-y-1.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-extrabold font-mono text-[var(--wasat-text)]">{f.currency}</span>
                    {isHuge ? (
                      <span className="text-[10px] px-1.5 py-0.5 rounded-md bg-amber-500/15 text-amber-800 dark:text-amber-300 font-semibold">
                        {f.change_vs_last_month_note || "較上月大幅變動（上月基期偏低）"}
                      </span>
                    ) : pct !== null && pct !== undefined ? (
                      <span className="text-[10px] px-1.5 py-0.5 rounded-md bg-[var(--wasat-surface)] border border-[var(--wasat-border)] font-mono font-bold text-[var(--wasat-text-muted)]">
                        較上月 {pct > 0 ? `+${pct}` : pct}%
                      </span>
                    ) : null}
                  </div>
                  <div className="grid grid-cols-3 gap-1 font-mono text-[11px]">
                    <div>
                      <span className="text-[10px] text-[var(--wasat-text-muted)] block">支出</span>
                      <span className="font-bold text-[#D97757] dark:text-[#E88D6D]">{f.total_spent.toLocaleString()}</span>
                    </div>
                    <div>
                      <span className="text-[10px] text-[var(--wasat-text-muted)] block">收入</span>
                      <span className="font-bold text-[#4F8A6E] dark:text-[#6EB08F]">{f.total_income.toLocaleString()}</span>
                    </div>
                    <div>
                      <span className="text-[10px] text-[var(--wasat-text-muted)] block">結餘</span>
                      <span className="font-bold text-[var(--wasat-text)]">{f.net_savings.toLocaleString()}</span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </WarmInteractiveCard>
  );
};
