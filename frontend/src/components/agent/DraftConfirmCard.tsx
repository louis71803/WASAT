import React, { useState } from "react";
import { Wrench, CheckCircle, XCircle } from "lucide-react";
import type {
  FinanceOptionsResponse,
  TransactionDraftConfirmRequest,
  TransactionDraftResponse,
} from "@/api/finance";

interface Props {
  draft: TransactionDraftResponse;
  options: FinanceOptionsResponse | null;
  onConfirm: (id: number, overrides: TransactionDraftConfirmRequest) => Promise<void>;
  onCancel: (id: number) => Promise<void>;
}

export const DraftConfirmCard: React.FC<Props> = ({
  draft,
  options,
  onConfirm,
  onCancel,
}) => {
  const [title, setTitle] = useState(draft.title);
  const [amount, setAmount] = useState(String(draft.amount));
  const [currency, setCurrency] = useState(draft.currency);
  const [sourceName, setSourceName] = useState(draft.source_name);
  const [category, setCategory] = useState(draft.category);
  const [submitting, setSubmitting] = useState(false);

  const accounts = options?.accounts.length
    ? options.accounts
    : [
        { id: "1", name: "Cash", currency_code: "TWD", currency_symbol: "$", current_balance: 0 },
        { id: "2", name: "Revolut EUR", currency_code: "EUR", currency_symbol: "€", current_balance: 0 },
      ];

  const currencies = options?.currencies.length
    ? options.currencies.map((c) => c.code)
    : ["TWD", "EUR", "USD"];

  const categories = options?.categories.length
    ? options.categories
    : ["餐飲", "交通", "娛樂", "學習", "居家", "其他"];

  const handleAccountChange = (accName: string) => {
    setSourceName(accName);
    const matched = accounts.find((a) => a.name === accName);
    if (matched?.currency_code) {
      setCurrency(matched.currency_code);
    }
  };

  const handleConfirmClick = async () => {
    setSubmitting(true);
    try {
      await onConfirm(draft.id, {
        title: title.trim() || draft.title,
        amount: parseFloat(amount) || draft.amount,
        currency,
        source_name: sourceName,
        category,
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="bg-amber-50 dark:bg-amber-950/40 border border-amber-300 dark:border-amber-800/80 rounded-2xl p-4 shadow-sm space-y-3">
      <div className="flex items-center justify-between">
        <span className="text-xs font-bold text-amber-700 dark:text-amber-300 flex items-center gap-1.5">
          <Wrench className="w-4 h-4" />
          待確認記帳草稿 (HITL 二次確認 — 可直接修改欄位後入帳)
        </span>
        <span className="text-[10px] bg-amber-200/80 dark:bg-amber-900/60 text-amber-800 dark:text-amber-200 px-2 py-0.5 rounded font-mono">
          Draft #{draft.id}
        </span>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 text-xs bg-white dark:bg-slate-900 p-3 rounded-xl border border-amber-200 dark:border-amber-900/40">
        <div>
          <label className="text-[10px] text-slate-400 block mb-1">品項</label>
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="w-full px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs"
          />
        </div>
        <div>
          <label className="text-[10px] text-slate-400 block mb-1">金額</label>
          <input
            type="number"
            step="any"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            className="w-full px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-mono"
          />
        </div>
        <div>
          <label className="text-[10px] text-slate-400 block mb-1">幣別</label>
          <select
            value={currency}
            onChange={(e) => setCurrency(e.target.value)}
            className="w-full px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-mono"
          >
            {currencies.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="text-[10px] text-slate-400 block mb-1">扣款帳戶</label>
          <select
            value={sourceName}
            onChange={(e) => handleAccountChange(e.target.value)}
            className="w-full px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs"
          >
            {accounts.map((acc) => (
              <option key={acc.name} value={acc.name}>
                {acc.name} ({acc.currency_code})
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="text-[10px] text-slate-400 block mb-1">分類</label>
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="w-full px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs"
          >
            {categories.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="flex items-center justify-end gap-2 pt-1">
        <button
          type="button"
          disabled={submitting}
          onClick={() => onCancel(draft.id)}
          className="px-3 py-1.5 rounded-xl border border-slate-300 dark:border-slate-700 text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 text-xs font-bold flex items-center gap-1"
        >
          <XCircle className="w-3.5 h-3.5" />
          取消
        </button>
        <button
          type="button"
          disabled={submitting}
          onClick={handleConfirmClick}
          className="px-4 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold flex items-center gap-1.5 shadow-sm active:scale-95 transition-all disabled:opacity-50"
        >
          <CheckCircle className="w-3.5 h-3.5" />
          {submitting ? "入帳中..." : "確認入帳"}
        </button>
      </div>
    </div>
  );
};
