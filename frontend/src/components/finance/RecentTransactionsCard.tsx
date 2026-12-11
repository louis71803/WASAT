import React, { useState } from "react";
import { History, Trash2, ArrowRightLeft, ArrowDownLeft, ArrowUpRight } from "lucide-react";
import { financeApi, type RecentTransactionItem } from "@/api/finance";

interface Props {
  items: RecentTransactionItem[];
  onDeleted: () => Promise<void>;
}

export const RecentTransactionsCard: React.FC<Props> = ({ items, onDeleted }) => {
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
    if (txType === "transfer") return <ArrowRightLeft className="w-3.5 h-3.5 text-sky-500" />;
    if (txType === "deposit") return <ArrowDownLeft className="w-3.5 h-3.5 text-emerald-500" />;
    return <ArrowUpRight className="w-3.5 h-3.5 text-amber-500" />;
  };

  return (
    <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm space-y-3">
      <h2 className="text-sm font-bold text-slate-900 dark:text-slate-100 flex items-center gap-2">
        <History className="w-4 h-4 text-indigo-500" />
        近期交易與錯帳刪除
      </h2>

      {items.length === 0 ? (
        <p className="text-xs text-slate-400 py-3 text-center">尚無近期交易紀錄。</p>
      ) : (
        <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
          {items.map((tx) => (
            <div
              key={tx.id}
              className="flex items-center justify-between p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/60 text-xs"
            >
              <div className="flex items-center gap-2.5 min-w-0">
                {renderIcon(tx.tx_type)}
                <div className="min-w-0">
                  <div className="font-semibold truncate text-slate-800 dark:text-slate-200">
                    {tx.title}
                  </div>
                  <div className="text-[10px] text-slate-400 font-mono truncate">
                    {tx.date} · {tx.source_name} → {tx.destination_name}
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-2 shrink-0 ml-2">
                <span className="font-mono font-bold text-slate-700 dark:text-slate-200">
                  {tx.currency} {tx.amount}
                </span>

                {confirmId === tx.id ? (
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      disabled={deletingId === tx.id}
                      onClick={() => handleDelete(tx.id)}
                      className="px-2 py-0.5 rounded bg-rose-600 text-white text-[10px] font-bold"
                    >
                      確認刪除
                    </button>
                    <button
                      type="button"
                      onClick={() => setConfirmId(null)}
                      className="px-1.5 py-0.5 rounded bg-slate-200 dark:bg-slate-700 text-[10px]"
                    >
                      取消
                    </button>
                  </div>
                ) : (
                  <button
                    type="button"
                    onClick={() => setConfirmId(tx.id)}
                    title="刪除此筆交易"
                    className="p-1 text-slate-400 hover:text-rose-500 transition-colors"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
