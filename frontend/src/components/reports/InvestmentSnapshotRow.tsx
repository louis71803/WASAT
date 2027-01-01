import React from "react";
import { Check, Pencil, Trash2 } from "lucide-react";
import type {
  FireflyAccountPreview,
  InvestmentAccountResponse,
} from "@/api/investments";

export interface SnapshotDraft {
  marketValue: string;
  costOverride: string;
  note: string;
  showExtra: boolean;
}

interface InvestmentSnapshotRowProps {
  account: InvestmentAccountResponse;
  month: string;
  fireflyAccount?: FireflyAccountPreview;
  draft: SnapshotDraft;
  saving: boolean;
  confirmDelete: boolean;
  onDraftChange: (next: SnapshotDraft) => void;
  onSaveSnapshot: () => void;
  onEdit: () => void;
  onRequestDelete: () => void;
  onConfirmDelete: () => void;
}

export const InvestmentSnapshotRow: React.FC<InvestmentSnapshotRowProps> = ({
  account,
  month,
  fireflyAccount,
  draft,
  saving,
  confirmDelete,
  onDraftChange,
  onSaveSnapshot,
  onEdit,
  onRequestDelete,
  onConfirmDelete,
}) => {
  const effCost = draft.costOverride.trim()
    ? Number(draft.costOverride)
    : fireflyAccount?.current_balance ?? null;
  const mvNum = draft.marketValue.trim() ? Number(draft.marketValue) : null;
  const pnl =
    mvNum !== null && effCost !== null && !Number.isNaN(mvNum) && !Number.isNaN(effCost)
      ? mvNum - effCost
      : null;
  const roi = pnl !== null && effCost !== null && effCost > 0 ? (pnl / effCost) * 100 : null;
  const inNw =
    account.firefly_account_type === "asset" &&
    (fireflyAccount ? fireflyAccount.include_net_worth : account.included_in_firefly_net_worth);

  return (
    <div className="p-3.5 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 space-y-2.5 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-extrabold text-[var(--wasat-text)]">{account.name}</span>
          <span className="px-2 py-0.5 rounded-lg bg-[var(--wasat-surface)] border border-[var(--wasat-border)] font-mono text-[10px] font-bold">
            {account.currency}
          </span>
          <span
            className={`px-2 py-0.5 rounded-lg text-[10px] font-semibold ${
              inNw
                ? "bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F]"
                : "bg-[var(--wasat-surface)] text-[var(--wasat-text-muted)]"
            }`}
          >
            {inNw ? "已連結 Firefly・僅加未實現損益" : "未計入 Firefly 淨值・計入全額市值"}
          </span>
        </div>

        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={onEdit}
            className="p-1.5 rounded-lg text-[var(--wasat-text-muted)] hover:bg-[var(--wasat-surface)] hover:text-[var(--wasat-text)]"
            title="編輯帳戶"
          >
            <Pencil className="w-3.5 h-3.5" />
          </button>
          {confirmDelete ? (
            <button
              type="button"
              onClick={onConfirmDelete}
              className="px-2 py-1 rounded-lg bg-rose-600 text-white text-[10px] font-bold"
            >
              確認刪除
            </button>
          ) : (
            <button
              type="button"
              onClick={onRequestDelete}
              className="p-1.5 rounded-lg text-[var(--wasat-text-muted)] hover:text-rose-600"
              title="刪除帳戶"
            >
              <Trash2 className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2.5">
        {fireflyAccount && (
          <div className="text-[11px] text-[var(--wasat-text-muted)] font-mono">
            Firefly {month} 本金：
            <strong className="text-[var(--wasat-text)]">
              {fireflyAccount.current_balance.toLocaleString()} {account.currency}
            </strong>
          </div>
        )}
        <div className="flex items-center gap-1.5 ml-auto">
          <span className="text-[11px] text-[var(--wasat-text-muted)]">月底市值</span>
          <input
            type="text"
            inputMode="decimal"
            value={draft.marketValue}
            onChange={(e) => onDraftChange({ ...draft, marketValue: e.target.value })}
            placeholder="輸入市值"
            className="w-28 px-2.5 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] font-mono text-right text-[var(--wasat-text)] outline-none focus:border-[#D97757]"
          />
          <button
            type="button"
            onClick={onSaveSnapshot}
            disabled={saving}
            className="flex items-center gap-1 px-3 py-1.5 rounded-xl bg-[#4F8A6E] hover:bg-[#3F7259] text-white font-bold disabled:opacity-50"
          >
            <Check className="w-3.5 h-3.5" />
            <span>儲存</span>
          </button>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
        <button
          type="button"
          onClick={() => onDraftChange({ ...draft, showExtra: !draft.showExtra })}
          className="text-[var(--wasat-text-muted)] hover:text-[#D97757] underline decoration-dashed"
        >
          {draft.showExtra ? "收合修正本金／備註" : "展開選填修正本金／備註"}
        </button>
        {pnl !== null && (
          <span
            className={`font-mono font-bold ${
              pnl >= 0 ? "text-[#D97757] dark:text-[#E88D6D]" : "text-[#4F8A6E] dark:text-[#6EB08F]"
            }`}
          >
            未實現損益：{pnl >= 0 ? "+" : ""}
            {pnl.toLocaleString(undefined, { maximumFractionDigits: 2 })} {account.currency}
            {roi !== null ? ` (${roi >= 0 ? "+" : ""}${roi.toFixed(1)}%)` : ""}
          </span>
        )}
      </div>

      {draft.showExtra && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1">
          <input
            type="text"
            inputMode="decimal"
            value={draft.costOverride}
            onChange={(e) => onDraftChange({ ...draft, costOverride: e.target.value })}
            placeholder="選填：覆寫累計本金（留空沿用 Firefly）"
            className="px-2.5 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] font-mono text-[11px] text-[var(--wasat-text)] outline-none focus:border-[#D97757]"
          />
          <input
            type="text"
            value={draft.note}
            onChange={(e) => onDraftChange({ ...draft, note: e.target.value })}
            placeholder="選填：備註（如含股息／持股摘要）"
            className="px-2.5 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] text-[11px] text-[var(--wasat-text)] outline-none focus:border-[#D97757]"
          />
        </div>
      )}
    </div>
  );
};
