import React, { useState } from "react";
import { Wrench, CheckCircle, XCircle, AlertTriangle } from "lucide-react";
import type {
  FinanceOptionsResponse,
  TransactionDraftConfirmRequest,
  TransactionDraftResponse,
} from "@/api/finance";
import { TagSelector } from "@/components/finance/TagSelector";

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
  const accounts = options?.accounts ?? [];
  const validAccountNames = new Set(accounts.map((a) => a.name));
  const validCurrencyCodes = new Set((options?.currencies ?? []).map((c) => c.code));

  const initCurrencyValid =
    validCurrencyCodes.size === 0 || validCurrencyCodes.has(draft.currency);
  const initSourceValid =
    draft.tx_type === "deposit" ||
    validAccountNames.size === 0 ||
    validAccountNames.has(draft.source_name);
  const initDestValid =
    draft.tx_type !== "transfer" ||
    validAccountNames.size === 0 ||
    validAccountNames.has(draft.destination_name);

  const [title, setTitle] = useState(draft.title);
  const [amount, setAmount] = useState(String(Math.abs(draft.amount)));
  const [currency, setCurrency] = useState(initCurrencyValid ? draft.currency : "");
  const [sourceName, setSourceName] = useState(initSourceValid ? draft.source_name : "");
  const [destName, setDestName] = useState(initDestValid ? draft.destination_name : "");
  const [category, setCategory] = useState(draft.category || "");
  const [selectedTags, setSelectedTags] = useState<string[]>(draft.tags || []);
  const [submitting, setSubmitting] = useState(false);

  const currencies = options?.currencies.length
    ? options.currencies.map((c) => c.code)
    : ["TWD", "EUR", "USD"];
  const categories = options?.categories.length
    ? options.categories
    : ["餐飲", "交通", "娛樂", "學習", "居家", "其他"];

  const isSourceOk = draft.tx_type === "deposit" || Boolean(sourceName && (validAccountNames.size === 0 || validAccountNames.has(sourceName)));
  const isCurrencyOk = Boolean(currency && (validCurrencyCodes.size === 0 || validCurrencyCodes.has(currency)));
  const isDestOk = draft.tx_type !== "transfer" || Boolean(destName && destName !== sourceName && (validAccountNames.size === 0 || validAccountNames.has(destName)));
  const canConfirm = isSourceOk && isCurrencyOk && isDestOk && (parseFloat(amount) > 0);
  const hasWarnings = !canConfirm || (draft.validation_warnings?.length ?? 0) > 0;

  const handleAccountChange = (accName: string) => {
    setSourceName(accName);
    const matched = accounts.find((a) => a.name === accName);
    if (matched?.currency_code) setCurrency(matched.currency_code);
  };

  const handleConfirmClick = async () => {
    if (!canConfirm) return;
    setSubmitting(true);
    try {
      await onConfirm(draft.id, {
        title: title.trim() || draft.title,
        amount: Math.abs(parseFloat(amount) || draft.amount),
        currency,
        source_name: sourceName || draft.source_name,
        destination_name: draft.tx_type === "transfer" ? destName : (destName || ""),
        category,
        tags: selectedTags,
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className={`rounded-2xl p-4 shadow-sm space-y-3 border ${
        hasWarnings
          ? "bg-rose-50 dark:bg-rose-950/30 border-rose-400 dark:border-rose-700"
          : "bg-amber-50 dark:bg-amber-950/40 border-amber-300 dark:border-amber-800/80"
      }`}
    >
      <div className="flex items-center justify-between">
        <span
          className={`text-xs font-bold flex items-center gap-1.5 ${
            hasWarnings ? "text-rose-700 dark:text-rose-300" : "text-amber-700 dark:text-amber-300"
          }`}
        >
          {hasWarnings ? <AlertTriangle className="w-4 h-4" /> : <Wrench className="w-4 h-4" />}
          {hasWarnings ? "請修正無效帳戶或幣別後再確認入帳" : "待確認記帳草稿 (HITL 二次確認)"}
        </span>
        <span className="text-[10px] bg-slate-200/80 dark:bg-slate-800 px-2 py-0.5 rounded font-mono">
          Draft #{draft.id} · {draft.tx_type}
        </span>
      </div>

      {draft.validation_warnings?.length > 0 && (
        <ul className="text-[11px] text-rose-700 dark:text-rose-300 bg-rose-100/80 dark:bg-rose-900/40 p-2.5 rounded-xl list-disc list-inside space-y-0.5">
          {draft.validation_warnings.map((w, idx) => (
            <li key={idx}>{w}</li>
          ))}
        </ul>
      )}

      <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 text-xs bg-white dark:bg-slate-900 p-3 rounded-xl border border-slate-200 dark:border-slate-800">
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
            className={`w-full px-2 py-1 rounded-lg border text-xs font-mono ${
              !isCurrencyOk
                ? "border-rose-500 bg-rose-50 dark:bg-rose-950/60 text-rose-700"
                : "border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            }`}
          >
            <option value="">⚠️ 請選擇有效幣別</option>
            {currencies.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="text-[10px] text-slate-400 block mb-1">
            {draft.tx_type === "transfer" ? "轉出帳戶" : "扣款帳戶"}
          </label>
          <select
            value={sourceName}
            onChange={(e) => handleAccountChange(e.target.value)}
            className={`w-full px-2 py-1 rounded-lg border text-xs ${
              !isSourceOk
                ? "border-rose-500 bg-rose-50 dark:bg-rose-950/60 text-rose-700"
                : "border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            }`}
          >
            <option value="">⚠️ 請選擇有效帳戶</option>
            {accounts.map((acc) => (
              <option key={acc.name} value={acc.name}>
                {acc.name} ({acc.currency_code})
              </option>
            ))}
          </select>
        </div>
        {draft.tx_type === "transfer" ? (
          <div>
            <label className="text-[10px] text-slate-400 block mb-1">轉入帳戶</label>
            <select
              value={destName}
              onChange={(e) => setDestName(e.target.value)}
              className={`w-full px-2 py-1 rounded-lg border text-xs ${
                !isDestOk
                  ? "border-rose-500 bg-rose-50 dark:bg-rose-950/60 text-rose-700"
                  : "border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
              }`}
            >
              <option value="">⚠️ 請選擇轉入帳戶</option>
              {accounts.map((acc) => (
                <option key={acc.name} value={acc.name}>
                  {acc.name} ({acc.currency_code})
                </option>
              ))}
            </select>
          </div>
        ) : (
          <div>
            <label className="text-[10px] text-slate-400 block mb-1">分類</label>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs"
            >
              <option value="">（未分類）</option>
              {categories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {options?.tags && options.tags.length > 0 && (
        <div className="bg-white dark:bg-slate-900 p-2.5 rounded-xl border border-slate-200 dark:border-slate-800">
          <TagSelector
            availableTags={options.tags}
            selectedTags={selectedTags}
            onChange={setSelectedTags}
            disabled={submitting}
          />
        </div>
      )}

      <div className="flex items-center justify-end gap-2 pt-1">
        <button
          type="button"
          disabled={submitting}
          onClick={() => onCancel(draft.id)}
          className="px-3 py-1.5 rounded-xl border border-slate-300 dark:border-slate-700 text-slate-600 dark:text-slate-400 hover:bg-slate-100 text-xs font-bold flex items-center gap-1"
        >
          <XCircle className="w-3.5 h-3.5" /> 取消
        </button>
        <button
          type="button"
          disabled={submitting || !canConfirm}
          onClick={handleConfirmClick}
          className="px-4 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold flex items-center gap-1.5 shadow-sm disabled:opacity-40 disabled:cursor-not-allowed"
        >
          <CheckCircle className="w-3.5 h-3.5" />
          {submitting ? "入帳中..." : "確認入帳"}
        </button>
      </div>
    </div>
  );
};
