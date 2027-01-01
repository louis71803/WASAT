import React, { useCallback, useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Briefcase, Coins, Plus, X } from "lucide-react";
import {
  investmentsApi,
  type AssetSnapshotResponse,
  type FireflyAccountPreview,
  type InvestmentAccountCreate,
  type InvestmentAccountResponse,
} from "@/api/investments";
import { WarmMonthPicker } from "@/components/common/WarmMonthPicker";
import { InvestmentAccountForm } from "@/components/reports/InvestmentAccountForm";
import { InvestmentFxSection } from "@/components/reports/InvestmentFxSection";
import {
  InvestmentSnapshotRow,
  type SnapshotDraft,
} from "@/components/reports/InvestmentSnapshotRow";

interface InvestmentAccountsModalProps {
  open: boolean;
  defaultMonth: string;
  onClose: () => void;
  onUpdated: () => void;
}

export const InvestmentAccountsModal: React.FC<InvestmentAccountsModalProps> = ({
  open,
  defaultMonth,
  onClose,
  onUpdated,
}) => {
  const [tab, setTab] = useState<"accounts" | "fx">("accounts");
  const [month, setMonth] = useState(defaultMonth);
  const [accounts, setAccounts] = useState<InvestmentAccountResponse[]>([]);
  const [ffAssets, setFfAssets] = useState<FireflyAccountPreview[]>([]);
  const [ffExpenses, setFfExpenses] = useState<FireflyAccountPreview[]>([]);
  const [drafts, setDrafts] = useState<Record<number, SnapshotDraft>>({});
  const [loading, setLoading] = useState(false);
  const [savingId, setSavingId] = useState<number | null>(null);
  const [editingAccount, setEditingAccount] = useState<InvestmentAccountResponse | "new" | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  useEffect(() => {
    if (open) setMonth(defaultMonth);
  }, [open, defaultMonth]);

  const loadAll = useCallback(async (targetMonth: string) => {
    setLoading(true);
    try {
      const [accs, snaps, assets, expenses] = await Promise.all([
        investmentsApi.listAccounts(false),
        investmentsApi.listSnapshots(targetMonth),
        investmentsApi.listFireflyAccounts(targetMonth, "asset").catch(() => []),
        investmentsApi.listFireflyAccounts(targetMonth, "expense").catch(() => []),
      ]);
      setAccounts(accs);
      setFfAssets(assets);
      setFfExpenses(expenses);
      const snapMap = new Map<number, AssetSnapshotResponse>(snaps.map((s) => [s.account_id, s]));
      const nextDrafts: Record<number, SnapshotDraft> = {};
      for (const acc of accs) {
        const snap = snapMap.get(acc.id);
        nextDrafts[acc.id] = {
          marketValue: snap?.market_value ?? "",
          costOverride: snap?.cost_basis_override ?? "",
          note: snap?.note ?? "",
          showExtra: Boolean(snap?.cost_basis_override || snap?.note),
        };
      }
      setDrafts(nextDrafts);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (open && tab === "accounts") void loadAll(month);
  }, [open, tab, month, loadAll]);

  if (!open) return null;

  const findFfBalance = (acc: InvestmentAccountResponse): FireflyAccountPreview | undefined => {
    if (!acc.firefly_account_id) return undefined;
    const pool = acc.firefly_account_type === "expense" ? ffExpenses : ffAssets;
    return pool.find((f) => f.id === acc.firefly_account_id);
  };

  const handleSaveAccount = async (payload: InvestmentAccountCreate) => {
    setSavingId(-1);
    setFeedback(null);
    try {
      if (editingAccount && editingAccount !== "new") {
        await investmentsApi.updateAccount(editingAccount.id, payload);
        setFeedback(`已更新投資帳戶「${payload.name}」`);
      } else {
        await investmentsApi.createAccount(payload);
        setFeedback(`已新增投資帳戶「${payload.name}」`);
      }
      setEditingAccount(null);
      await loadAll(month);
      onUpdated();
    } finally {
      setSavingId(null);
    }
  };

  const handleDeleteAccount = async (id: number) => {
    setSavingId(id);
    try {
      await investmentsApi.deleteAccount(id);
      setConfirmDeleteId(null);
      setFeedback("已刪除投資帳戶與相關快照。");
      await loadAll(month);
      onUpdated();
    } finally {
      setSavingId(null);
    }
  };

  const handleSaveSnapshot = async (acc: InvestmentAccountResponse) => {
    const d = drafts[acc.id];
    if (!d || !d.marketValue.trim()) {
      setFeedback(`請先輸入「${acc.name}」於 ${month} 的月底市值。`);
      return;
    }
    setSavingId(acc.id);
    setFeedback(null);
    try {
      await investmentsApi.upsertSnapshot({
        account_id: acc.id,
        snapshot_month: month,
        market_value: d.marketValue.trim(),
        cost_basis_override: d.costOverride.trim() || null,
        note: d.note.trim(),
      });
      setFeedback(`已儲存「${acc.name}」${month} 月底市值快照！`);
      await loadAll(month);
      onUpdated();
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "儲存快照失敗");
    } finally {
      setSavingId(null);
    }
  };

  return createPortal(
    <div
      className="fixed inset-0 z-[60] flex items-center justify-center bg-black/45 backdrop-blur-sm p-4"
      role="dialog"
      aria-modal="true"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="w-full max-w-2xl max-h-[86vh] flex flex-col rounded-3xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] shadow-2xl overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b border-dashed border-[var(--wasat-border)]">
          <div className="flex items-center gap-2 font-extrabold text-sm text-[var(--wasat-text)]">
            <Briefcase className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
            <span>投資帳戶市值與匯率設定</span>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-xl text-[var(--wasat-text-muted)] hover:bg-[var(--wasat-surface-muted)]"
            aria-label="關閉"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="px-5 pt-3 flex items-center gap-1.5">
          {(
            [
              ["accounts", "投資帳戶與月底市值", Briefcase],
              ["fx", "參考匯率設定", Coins],
            ] as const
          ).map(([key, label, Icon]) => (
            <button
              key={key}
              type="button"
              onClick={() => setTab(key)}
              className={`flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-xs font-bold transition ${
                tab === key
                  ? "bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D]"
                  : "text-[var(--wasat-text-muted)] hover:bg-[var(--wasat-surface-muted)]"
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              <span>{label}</span>
            </button>
          ))}
        </div>

        <div className="p-5 overflow-y-auto space-y-4">
          {tab === "fx" ? (
            <InvestmentFxSection onUpdated={onUpdated} />
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <div className="flex items-center gap-2">
                  <span className="font-bold text-[var(--wasat-text-muted)]">快照月份：</span>
                  <WarmMonthPicker
                    value={month}
                    onChange={(ym) => {
                      if (ym) setMonth(ym);
                    }}
                    allowClear={false}
                  />
                </div>
                <button
                  type="button"
                  onClick={() => setEditingAccount("new")}
                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white font-bold shadow-sm"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>新增投資帳戶</span>
                </button>
              </div>

              {feedback && (
                <div className="p-2.5 rounded-xl bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D] text-xs font-semibold">
                  {feedback}
                </div>
              )}

              {editingAccount && (
                <InvestmentAccountForm
                  initial={editingAccount === "new" ? null : editingAccount}
                  fireflyAssets={ffAssets}
                  fireflyExpenses={ffExpenses}
                  saving={savingId === -1}
                  onSubmit={handleSaveAccount}
                  onCancel={() => setEditingAccount(null)}
                />
              )}

              {loading ? (
                <div className="py-8 text-center text-xs text-[var(--wasat-text-muted)]">載入投資帳戶與 Firefly 餘額中…</div>
              ) : accounts.length === 0 ? (
                <div className="p-6 rounded-2xl border border-dashed border-[var(--wasat-border)] text-center text-xs text-[var(--wasat-text-muted)] space-y-1">
                  <p className="font-bold text-[var(--wasat-text)]">尚未設定任何投資帳戶</p>
                  <p>點擊右上角「新增投資帳戶」，可連結 Firefly III 證券本金並於月底 10 秒填入現值，自動算出零重複計算總淨資產。</p>
                </div>
              ) : (
                <div className="space-y-3">
                  {accounts.map((acc) => (
                    <InvestmentSnapshotRow
                      key={acc.id}
                      account={acc}
                      month={month}
                      fireflyAccount={findFfBalance(acc)}
                      draft={drafts[acc.id] ?? { marketValue: "", costOverride: "", note: "", showExtra: false }}
                      saving={savingId === acc.id}
                      confirmDelete={confirmDeleteId === acc.id}
                      onDraftChange={(next) => setDrafts((prev) => ({ ...prev, [acc.id]: next }))}
                      onSaveSnapshot={() => void handleSaveSnapshot(acc)}
                      onEdit={() => setEditingAccount(acc)}
                      onRequestDelete={() => setConfirmDeleteId(acc.id)}
                      onConfirmDelete={() => void handleDeleteAccount(acc.id)}
                    />
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>,
    document.body
  );
};
