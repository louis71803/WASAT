import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Pencil, Save, Trash2, X } from "lucide-react";
import {
  financeApi,
  type FinanceOptionsResponse,
  type RecentTransactionItem,
} from "@/api/finance";
import { WarmDatePicker } from "@/components/common/WarmDatePicker";
import { WarmSelect } from "@/components/common/WarmSelect";
import { TagSelector } from "@/components/finance/TagSelector";

interface Props {
  tx: RecentTransactionItem | null;
  options: FinanceOptionsResponse | null;
  onClose: () => void;
  onSaved: () => Promise<void>;
}

export const TransactionEditModal: React.FC<Props> = ({
  tx,
  options,
  onClose,
  onSaved,
}) => {
  const [title, setTitle] = useState("");
  const [amount, setAmount] = useState("");
  const [txDate, setTxDate] = useState("");
  const [category, setCategory] = useState("");
  const [sourceName, setSourceName] = useState("");
  const [destName, setDestName] = useState("");
  const [tags, setTags] = useState<string[]>([]);
  const [extraTagsText, setExtraTagsText] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!tx) return;
    setTitle(tx.title);
    setAmount(String(tx.amount));
    setTxDate(tx.date.slice(0, 10));
    setCategory(tx.category || "");
    setSourceName(tx.source_name || "");
    setDestName(tx.destination_name || "");
    setTags(tx.tags ?? []);
    setExtraTagsText("");
    setNotes("");
    setConfirmDelete(false);
    setErrorMsg(null);
  }, [tx]);

  useEffect(() => {
    if (!tx) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [tx, onClose]);

  if (!tx) return null;

  const isTransfer = tx.tx_type === "transfer";
  const categoryList = options?.categories.length
    ? options.categories
    : ["餐飲", "交通", "娛樂", "學習", "居家", "其他"];
  const mergedCats = category && !categoryList.includes(category) ? [category, ...categoryList] : categoryList;
  const categoryOpts = [
    { value: "", label: "（未分類）" },
    ...mergedCats.map((c) => ({ value: c, label: c })),
  ];

  const accountNames = options?.accounts.map((a) => a.name) ?? [];
  const allAccounts = Array.from(
    new Set([...accountNames, ...(sourceName ? [sourceName] : []), ...(isTransfer && destName ? [destName] : [])])
  );
  const accountOpts = allAccounts.map((name) => {
    const matched = options?.accounts.find((a) => a.name === name);
    return { value: name, label: matched ? `${name} (${matched.currency_code})` : name };
  });

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const numAmt = parseFloat(amount);
    if (!title.trim() || Number.isNaN(numAmt) || numAmt <= 0) {
      setErrorMsg("請輸入有效的品項描述與大於 0 的金額。");
      return;
    }
    setSaving(true);
    setErrorMsg(null);
    try {
      const extraTags = extraTagsText
        .split(/[,，]/)
        .map((s) => s.trim())
        .filter(Boolean);
      const mergedTags = Array.from(new Set([...tags, ...extraTags]));
      await financeApi.updateTransaction(tx.id, {
        title: title.trim(),
        amount: numAmt,
        category: isTransfer ? tx.category : category,
        tx_date: txDate || undefined,
        source_name: tx.tx_type === "deposit" ? undefined : sourceName || undefined,
        destination_name: isTransfer ? destName || undefined : undefined,
        tags: mergedTags,
        notes: notes.trim() || undefined,
      });
      await onSaved();
      onClose();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    setSaving(true);
    setErrorMsg(null);
    try {
      await financeApi.deleteTransaction(tx.id);
      await onSaved();
      onClose();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  };

  const inputCls =
    "w-full px-3 py-1.5 text-xs rounded-xl border border-[#DFD4C4] dark:border-[#3A342E] bg-[#F7F3EB]/85 dark:bg-[#2A2622]/90 text-[var(--wasat-text)] focus:outline-none focus:ring-2 focus:ring-[#D97757]/25 focus:border-[#D97757]/60";

  return createPortal(
    <div
      className="fixed inset-0 z-[60] bg-[#2C2621]/35 backdrop-blur-[2px] flex items-center justify-center p-4"
      onClick={onClose}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-md rounded-2xl bg-[#FFFDF9] dark:bg-[#211E1B] border border-[#E5DDD0] dark:border-[#342F2A] shadow-2xl overflow-hidden text-[var(--wasat-text)]"
      >
        <div className="px-5 py-3.5 border-b border-[var(--wasat-border)] flex items-center justify-between">
          <h3 className="text-sm font-extrabold flex items-center gap-2">
            <Pencil className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
            <span>編輯交易紀錄</span>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-[var(--wasat-surface-muted)] text-[var(--wasat-text-muted)]">
              {tx.currency}
            </span>
          </h3>
          <button type="button" onClick={onClose} className="p-1.5 rounded-lg text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]">
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSave} className="p-5 space-y-3">
          {errorMsg && (
            <div className="p-2.5 rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-rose-600 dark:text-rose-300 text-xs">
              {errorMsg}
            </div>
          )}

          <div>
            <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">品項描述</label>
            <input type="text" required value={title} onChange={(e) => setTitle(e.target.value)} className={inputCls} />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">金額 ({tx.currency})</label>
              <input type="number" step="any" required value={amount} onChange={(e) => setAmount(e.target.value)} className={`${inputCls} font-mono`} />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">日期</label>
              <WarmDatePicker value={txDate} onChange={(ymd) => { if (ymd) setTxDate(ymd); }} className="w-full" />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            {!isTransfer && (
              <div>
                <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">分類</label>
                <WarmSelect size="sm" ariaLabel="分類" value={category} options={categoryOpts} onChange={setCategory} placeholder="（未分類）" />
              </div>
            )}
            {tx.tx_type !== "deposit" && accountOpts.length > 0 && (
              <div className={isTransfer ? "" : ""}>
                <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">
                  {isTransfer ? "轉出帳戶" : "扣款帳戶"}
                </label>
                <WarmSelect size="sm" ariaLabel="來源帳戶" value={sourceName} options={accountOpts} onChange={setSourceName} />
              </div>
            )}
            {isTransfer && accountOpts.length > 0 && (
              <div>
                <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">轉入帳戶</label>
                <WarmSelect size="sm" ariaLabel="轉入帳戶" value={destName} options={accountOpts} onChange={setDestName} />
              </div>
            )}
          </div>

          {options?.tags && options.tags.length > 0 && (
            <TagSelector availableTags={options.tags} selectedTags={tags} onChange={setTags} disabled={saving} />
          )}

          <div>
            <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">附加標籤（逗號分隔，選填）</label>
            <input type="text" value={extraTagsText} onChange={(e) => setExtraTagsText(e.target.value)} placeholder="例：聚餐, 報帳" className={inputCls} />
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">備註（選填）</label>
            <textarea rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="補充交易說明…" className={`${inputCls} resize-none`} />
          </div>

          <div className="pt-2 border-t border-[var(--wasat-border)] flex items-center justify-between gap-2">
            {confirmDelete ? (
              <div className="flex items-center gap-1.5">
                <button type="button" disabled={saving} onClick={() => void handleDelete()} className="px-2.5 py-1.5 rounded-xl bg-rose-600 hover:bg-rose-500 text-white text-[11px] font-bold">
                  確定刪除
                </button>
                <button type="button" onClick={() => setConfirmDelete(false)} className="px-2 py-1.5 rounded-xl border border-[var(--wasat-border)] text-[11px]">
                  取消
                </button>
              </div>
            ) : (
              <button type="button" disabled={saving} onClick={() => setConfirmDelete(true)} className="inline-flex items-center gap-1 text-[11px] font-semibold text-rose-500/85 hover:text-rose-600">
                <Trash2 className="w-3.5 h-3.5" />
                <span>刪除此筆交易</span>
              </button>
            )}

            <div className="flex items-center gap-2">
              <button type="button" disabled={saving} onClick={onClose} className="px-3.5 py-1.5 rounded-xl border border-[var(--wasat-border)] text-xs font-bold text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]">
                取消
              </button>
              <button type="submit" disabled={saving} className="px-4 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white text-xs font-bold inline-flex items-center gap-1.5 shadow-sm disabled:opacity-50">
                <Save className="w-3.5 h-3.5" />
                <span>{saving ? "儲存中..." : "儲存修改"}</span>
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>,
    document.body
  );
};
