import React, { useState } from "react";
import { History, ArrowRightLeft, ArrowDownLeft, ArrowUpRight } from "lucide-react";
import type {
  FinanceOptionsResponse,
  RecentTransactionItem,
} from "@/api/finance";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { TransactionEditModal } from "@/components/dashboard/TransactionEditModal";

interface Props {
  items: RecentTransactionItem[];
  options?: FinanceOptionsResponse | null;
  onDeleted: () => Promise<void>;
}

export const RecentTransactionsCard: React.FC<Props> = ({
  items,
  options = null,
  onDeleted,
}) => {
  const [editingTx, setEditingTx] = useState<RecentTransactionItem | null>(null);

  const renderIcon = (txType: string) => {
    if (txType === "transfer") {
      return (
        <ArrowRightLeft className="w-3.5 h-3.5 text-amber-600 dark:text-amber-400 shrink-0" />
      );
    }
    if (txType === "deposit") {
      return (
        <ArrowDownLeft className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D] shrink-0" />
      );
    }
    return (
      <ArrowUpRight className="w-3.5 h-3.5 text-[#4F8A6E] dark:text-[#6EB08F] shrink-0" />
    );
  };

  return (
    <>
      <WarmInteractiveCard glowTone="sage" padding="md" className="h-full" dataTourId="dashboard-recent-tx">
        <div className="flex flex-col h-full space-y-2.5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-extrabold text-[var(--wasat-text)] flex items-center gap-2">
              <History className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" />
              <span>近期交易與錯帳刪除</span>
            </h2>
            {items.length > 0 && (
              <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded-full bg-[#4F8A6E]/10 text-[#4F8A6E] dark:bg-[#6EB08F]/15 dark:text-[#6EB08F]">
                最近 {items.length} 筆
              </span>
            )}
          </div>

          {items.length === 0 ? (
            <div className="flex-1 flex items-center justify-center py-8">
              <p className="text-xs text-[var(--wasat-text-muted)] text-center">
                尚無近期交易紀錄。
              </p>
            </div>
          ) : (
            <div className="space-y-2 max-h-[245px] 2xl:max-h-[290px] overflow-y-auto pr-1">
              {items.map((tx) => (
                <div
                  key={tx.id}
                  role="button"
                  tabIndex={0}
                  title="點擊編輯或刪除此筆交易"
                  aria-label={`編輯或刪除交易「${tx.title}」`}
                  onClick={() => setEditingTx(tx)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      setEditingTx(tx);
                    }
                  }}
                  className="flex items-center justify-between gap-3 p-2.5 rounded-xl bg-[var(--wasat-surface-muted)]/85 border border-[var(--wasat-border)] text-xs cursor-pointer transition-colors hover:border-[#4F8A6E]/45 hover:bg-[#4F8A6E]/[0.04] focus:outline-none focus:ring-2 focus:ring-[#4F8A6E]/30"
                >
                  <div className="flex items-center gap-2.5 min-w-0 flex-1">
                    {renderIcon(tx.tx_type)}
                    <div className="min-w-0 flex-1">
                      <div className="font-semibold truncate text-[var(--wasat-text)]">
                        {tx.title}
                      </div>
                      <div className="text-[10px] text-[var(--wasat-text-muted)] font-mono truncate">
                        {tx.date} · {tx.source_name} → {tx.destination_name}
                      </div>
                    </div>
                  </div>

                  <span className="font-mono font-bold text-[var(--wasat-text)] shrink-0 whitespace-nowrap">
                    {tx.currency} {tx.amount.toLocaleString()}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </WarmInteractiveCard>

      <TransactionEditModal
        tx={editingTx}
        options={options}
        onClose={() => setEditingTx(null)}
        onSaved={onDeleted}
      />
    </>
  );
};
