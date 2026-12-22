import React, { useState } from "react";
import { History, Pencil, Trash2, ArrowRightLeft, ArrowDownLeft, ArrowUpRight } from "lucide-react";
import {
  financeApi,
  type FinanceOptionsResponse,
  type RecentTransactionItem,
} from "@/api/finance";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { TransactionEditModal } from "@/components/dashboard/TransactionEditModal";

interface Props {
  items: RecentTransactionItem[];
  options?: FinanceOptionsResponse | null;
  onDeleted: () => Promise<void>;
}

export const RecentTransactionsCard: React.FC<Props> = ({ items, options = null, onDeleted }) => {
  const [editingTx, setEditingTx] = useState<RecentTransactionItem | null>(null);
  const [confirmId, setConfirmId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const handleDelete = async (id: string) => {
    setDeletingId(id);
    try {
      await financeApi.deleteTransaction(id);
      setConfirmId(null);
      await onDeleted();
    } finally {
      setDeletingId(null);
    }
  };

  const renderIcon = (txType: string) => {
    if (txType === "transfer") return <ArrowRightLeft className="w-3.5 h-3.5 text-amber-600 dark:text-amber-400 shrink-0" />;
    if (txType === "deposit") return <ArrowDownLeft className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D] shrink-0" />;
    return <ArrowUpRight className="w-3.5 h-3.5 text-[#4F8A6E] dark:text-[#6EB08F] shrink-0" />;
  };

  return (
    <>
    <WarmInteractiveCard glowTone="sage" padding="md" className="h-full">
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
            <p className="text-xs text-[var(--wasat-text-muted)] text-center">尚無近期交易紀錄。</p>
          </div>
        ) : (
          <div className="space-y-2 max-h-[245px] 2xl:max-h-[290px] overflow-y-auto pr-1">
            {items.map((tx) => (
              <div
                key={tx.id}
                className="flex items-center justify-between p-2.5 rounded-xl bg-[var(--wasat-surface-muted)]/85 border border-[var(--wasat-border)] text-xs transition-colors hover:border-[#4F8A6E]/40"
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  {renderIcon(tx.tx_type)}
                  <div className="min-w-0">
                    <div className="font-semibold truncate text-[var(--wasat-text)]">
                      {tx.title}
                    </div>
                    <div className="text-[10px] text-[var(--wasat-text-muted)] font-mono truncate">
                      {tx.date} · {tx.source_name} → {tx.destination_name}
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0 ml-2">
                  <span className="font-mono font-bold text-[var(--wasat-text)]">
                    {tx.currency} {tx.amount.toLocaleString()}
                  </span>

                  {confirmId === tx.id ? (
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        disabled={deletingId === tx.id}
                        onClick={() => void handleDelete(tx.id)}
                        className="px-2 py-0.5 rounded-lg bg-rose-600 hover:bg-rose-500 text-white text-[10px] font-bold"
                      >
                        確認刪除
                      </button>
                      <button
                        type="button"
                        onClick={() => setConfirmId(null)}
                        className="px-1.5 py-0.5 rounded-lg bg-[var(--wasat-surface)] border border-[var(--wasat-border)] text-[10px]"
                      >
                        取消
                      </button>
                    </div>
                  ) : (
                    <div className="flex items-center gap-0.5">
                      <button
                        type="button"
                        onClick={() => setEditingTx(tx)}
                        title="編輯此筆交易"
                        className="p-1 text-[#756B61]/70 dark:text-[#A3988C]/70 hover:text-[#D97757] dark:hover:text-[#E88D6D] transition-colors"
                      >
                        <Pencil className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => setConfirmId(tx.id)}
                        title="刪除此筆交易"
                        className="p-1 text-[#756B61]/70 dark:text-[#A3988C]/70 hover:text-rose-500 transition-colors"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  )}
                </div>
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
