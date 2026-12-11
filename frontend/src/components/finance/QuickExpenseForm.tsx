import React, { useState, useEffect } from "react";
import { PlusCircle } from "lucide-react";
import {
  financeApi,
  type FinanceOptionsResponse,
  type TransactionCreateRequest,
} from "@/api/finance";

interface Props {
  currency: string;
  options: FinanceOptionsResponse | null;
  onCurrencyChange: (c: string) => void;
  onRecorded: () => Promise<void>;
}

export const QuickExpenseForm: React.FC<Props> = ({
  currency,
  options,
  onCurrencyChange,
  onRecorded,
}) => {
  const [title, setTitle] = useState("");
  const [amount, setAmount] = useState("");
  const [category, setCategory] = useState("餐飲");
  const [sourceName, setSourceName] = useState("");
  const [formCurrency, setFormCurrency] = useState(currency);
  const [posting, setPosting] = useState(false);
  const [msg, setMsg] = useState<{ text: string; isErr: boolean } | null>(null);

  // Sync default account & its currency immediately when Firefly options load
  useEffect(() => {
    if (options && options.accounts.length > 0 && !sourceName) {
      const firstAcc = options.accounts[0];
      setSourceName(firstAcc.name);
      if (firstAcc.currency_code) {
        setFormCurrency(firstAcc.currency_code);
        onCurrencyChange(firstAcc.currency_code);
      }
    }
    if (options && options.categories.length > 0 && !options.categories.includes(category)) {
      setCategory(options.categories[0]);
    }
  }, [options, sourceName, category, onCurrencyChange]);

  const handleAccountSelect = (accName: string) => {
    setSourceName(accName);
    const matched = options?.accounts.find((a) => a.name === accName);
    if (matched?.currency_code) {
      setFormCurrency(matched.currency_code);
      onCurrencyChange(matched.currency_code);
    }
  };

  const handleCurrencySelect = (currCode: string) => {
    setFormCurrency(currCode);
    onCurrencyChange(currCode);
  };

  const handleQuickAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title || !amount || parseFloat(amount) <= 0) return;
    setPosting(true);
    setMsg(null);
    try {
      const req: TransactionCreateRequest = {
        title,
        amount: parseFloat(amount),
        category,
        currency: formCurrency,
        source_name: sourceName || "Cash",
        tx_type: "withdrawal",
      };
      await financeApi.createTransaction(req);
      setTitle("");
      setAmount("");
      setMsg({ text: `成功記錄：${title} (${formCurrency} ${amount})`, isErr: false });
      await onRecorded();
    } catch (err: unknown) {
      const errMsg = err instanceof Error ? err.message : String(err);
      setMsg({ text: `記帳失敗：${errMsg}`, isErr: true });
    } finally {
      setPosting(false);
    }
  };

  const enabledCurrencies = options?.currencies.length
    ? options.currencies
    : [
        { code: "TWD", name: "New Taiwan Dollar", symbol: "NT$" },
        { code: "EUR", name: "Euro", symbol: "€" },
        { code: "USD", name: "US Dollar", symbol: "$" },
      ];

  return (
    <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm">
      <h2 className="text-sm font-bold text-slate-900 dark:text-slate-100 mb-3 flex items-center gap-2">
        <PlusCircle className="w-4 h-4 text-indigo-500" />
        快速手動記帳
      </h2>
      {msg && (
        <div
          className={`p-2.5 mb-3 rounded-xl text-xs font-medium ${
            msg.isErr
              ? "bg-rose-50 dark:bg-rose-950/50 text-rose-600 border border-rose-200"
              : "bg-emerald-50 dark:bg-emerald-950/50 text-emerald-600 border border-emerald-200"
          }`}
        >
          {msg.text}
        </div>
      )}
      <form onSubmit={handleQuickAdd} className="space-y-3">
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">品項描述</label>
          <input
            type="text"
            required
            placeholder="例：午餐拉麵、超市日用品"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
          />
        </div>
        <div className="grid grid-cols-3 gap-2.5">
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">金額</label>
            <input
              type="number"
              step="any"
              required
              placeholder="0.0"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            />
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">幣別</label>
            <select
              value={formCurrency}
              onChange={(e) => handleCurrencySelect(e.target.value)}
              className="w-full px-2.5 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            >
              {enabledCurrencies.map((c) => (
                <option key={c.code} value={c.code}>
                  {c.code} ({c.symbol})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">分類</label>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full px-2.5 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            >
              {(options?.categories.length
                ? options.categories
                : ["餐飲", "交通", "娛樂", "學習", "其他"]
              ).map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </div>
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">
            扣款帳戶 (切換時自動帶入帳戶預設幣別)
          </label>
          <select
            value={sourceName || (options?.accounts[0]?.name ?? "Cash")}
            onChange={(e) => handleAccountSelect(e.target.value)}
            className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
          >
            {(options?.accounts.length
              ? options.accounts
              : [{ name: "Cash", currency_code: "TWD" }]
            ).map((acc) => (
              <option key={acc.name} value={acc.name}>
                {acc.name} ({acc.currency_code})
              </option>
            ))}
          </select>
        </div>
        <button
          type="submit"
          disabled={posting}
          className="w-full py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-xs shadow-md disabled:opacity-50"
        >
          {posting ? "寫入 Firefly..." : "送出記帳"}
        </button>
      </form>
    </div>
  );
};
