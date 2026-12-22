import React, { useState, useEffect } from "react";
import { PlusCircle } from "lucide-react";
import {
  financeApi,
  type FinanceOptionsResponse,
  type TransactionCreateRequest,
  type TxType,
} from "@/api/finance";
import { TagSelector } from "@/components/finance/TagSelector";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";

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
  const [txType, setTxType] = useState<TxType>("withdrawal");
  const [title, setTitle] = useState("");
  const [amount, setAmount] = useState("");
  const [category, setCategory] = useState("");
  const [selectedTags, setSelectedTags] = useState<string[]>([]);
  const [sourceName, setSourceName] = useState("");
  const [destName, setDestName] = useState("");
  const [formCurrency, setFormCurrency] = useState(currency);
  const [posting, setPosting] = useState(false);
  const [msg, setMsg] = useState<{ text: string; isErr: boolean } | null>(null);

  useEffect(() => {
    if (options && options.accounts.length > 0 && !sourceName) {
      const firstAcc = options.accounts[0];
      setSourceName(firstAcc.name);
      if (options.accounts.length > 1) setDestName(options.accounts[1].name);
      if (firstAcc.currency_code) {
        setFormCurrency(firstAcc.currency_code);
        onCurrencyChange(firstAcc.currency_code);
      }
    }
    if (options && category && options.categories.length > 0 && !options.categories.includes(category)) {
      setCategory("");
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

  const handleQuickAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title || !amount || parseFloat(amount) <= 0) return;
    setPosting(true);
    setMsg(null);
    try {
      const activeSource = sourceName || options?.accounts[0]?.name || "Cash";
      const req: TransactionCreateRequest = {
        title,
        amount: parseFloat(amount),
        category: txType === "transfer" ? "轉帳" : category,
        currency: formCurrency,
        tx_type: txType,
        source_name: txType === "deposit" ? "" : activeSource,
        destination_name:
          txType === "transfer"
            ? destName || options?.accounts[1]?.name || activeSource
            : txType === "deposit"
            ? activeSource
            : "",
        tags: selectedTags,
      };
      await financeApi.createTransaction(req);
      setTitle("");
      setAmount("");
      setSelectedTags([]);
      setMsg({ text: `成功記錄 (${txType})：${title} (${formCurrency} ${amount})`, isErr: false });
      await onRecorded();
    } catch (err: unknown) {
      setMsg({ text: `記帳失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setPosting(false);
    }
  };

  const enabledCurrencies = options?.currencies.length
    ? options.currencies
    : [
        { code: "TWD", name: "TWD", symbol: "NT$" },
        { code: "EUR", name: "EUR", symbol: "€" },
        { code: "USD", name: "USD", symbol: "$" },
      ];

  const accounts = options?.accounts.length
    ? options.accounts
    : [{ id: "1", name: "Cash", currency_code: "TWD", currency_symbol: "NT$", current_balance: 0 }];

  return (
    <WarmInteractiveCard glowTone="terracotta" padding="md" className="h-full">
      <div className="space-y-2.5">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-sm font-extrabold flex items-center gap-2 text-[var(--wasat-text)]">
            <PlusCircle className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" /> 快速手動記帳
          </h2>
          <div className="flex rounded-xl bg-[var(--wasat-surface-muted)] border border-[var(--wasat-border)] p-0.5 text-[11px] font-bold">
            {(
              [
                ["withdrawal", "支出"],
                ["deposit", "收入"],
                ["transfer", "轉帳"],
              ] as const
            ).map(([val, lbl]) => (
              <button
                key={val}
                type="button"
                onClick={() => setTxType(val)}
                className={`px-2.5 py-0.5 rounded-lg transition-all ${
                  txType === val
                    ? "bg-[#D97757] dark:bg-[#E88D6D] text-white shadow-sm"
                    : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
                }`}
              >
                {lbl}
              </button>
            ))}
          </div>
        </div>

      {msg && (
        <div
          className={`p-2.5 rounded-xl text-xs font-medium ${
            msg.isErr ? "bg-rose-50 text-rose-600 border border-rose-200" : "bg-emerald-50 text-emerald-600 border border-emerald-200"
          }`}
        >
          {msg.text}
        </div>
      )}

      <form onSubmit={handleQuickAdd} className="space-y-2.5">
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-0.5">
            {txType === "transfer" ? "轉帳備註" : "品項描述"}
          </label>
          <input
            type="text"
            required
            placeholder={txType === "transfer" ? "例：從台銀轉入 Revolut" : "例：午餐拉麵、薪資入帳"}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="w-full px-3 py-1.5 text-sm rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
          />
        </div>
        <div className="grid grid-cols-3 gap-2">
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-0.5">金額</label>
            <input
              type="number"
              step="any"
              required
              placeholder="0.0"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              className="w-full px-3 py-1.5 text-sm font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            />
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-0.5">幣別</label>
            <select
              value={formCurrency}
              onChange={(e) => {
                setFormCurrency(e.target.value);
                onCurrencyChange(e.target.value);
              }}
              className="w-full px-2 py-1.5 text-sm font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            >
              {enabledCurrencies.map((c) => (
                <option key={c.code} value={c.code}>
                  {c.code} ({c.symbol})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-0.5">分類</label>
            <select
              disabled={txType === "transfer"}
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full px-2 py-1.5 text-sm rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 disabled:opacity-50"
            >
              <option value="">（未分類）</option>
              {(options?.categories.length ? options.categories : ["餐飲", "交通", "娛樂", "學習", "其他"]).map(
                (cat) => (
                  <option key={cat} value={cat}>
                    {cat}
                  </option>
                )
              )}
            </select>
          </div>
        </div>

        {options?.tags && options.tags.length > 0 && (
          <TagSelector
            availableTags={options.tags}
            selectedTags={selectedTags}
            onChange={setSelectedTags}
            disabled={posting}
          />
        )}

        <div className={txType === "transfer" ? "grid grid-cols-2 gap-2" : ""}>
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-0.5">
              {txType === "transfer" ? "轉出帳戶" : txType === "deposit" ? "入帳帳戶" : "扣款帳戶"}
            </label>
            <select
              value={sourceName || accounts[0].name}
              onChange={(e) => handleAccountSelect(e.target.value)}
              className="w-full px-3 py-1.5 text-sm rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            >
              {accounts.map((acc) => (
                <option key={acc.name} value={acc.name}>
                  {acc.name} ({acc.currency_code})
                </option>
              ))}
            </select>
          </div>
          {txType === "transfer" && (
            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-0.5">轉入帳戶</label>
              <select
                value={destName || accounts[accounts.length > 1 ? 1 : 0].name}
                onChange={(e) => setDestName(e.target.value)}
                className="w-full px-3 py-1.5 text-sm rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
              >
                {accounts.map((acc) => (
                  <option key={acc.name} value={acc.name}>
                    {acc.name} ({acc.currency_code})
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>

        <button
          type="submit"
          disabled={posting}
          className="w-full py-2 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold text-xs shadow-sm transition-colors disabled:opacity-50"
        >
          {posting ? "寫入 Firefly..." : "送出記帳"}
        </button>
      </form>
      </div>
    </WarmInteractiveCard>
  );
};
