import React, { useMemo, useState } from "react";
import { AlertTriangle, Check, X } from "lucide-react";
import {
  type FireflyAccountLinkType,
  type FireflyAccountPreview,
  type InvestmentAccountCreate,
  type InvestmentAccountResponse,
} from "@/api/investments";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";

const CURRENCY_OPTIONS: WarmSelectOption[] = [
  { value: "TWD", label: "TWD 新台幣" },
  { value: "USD", label: "USD 美元" },
  { value: "EUR", label: "EUR 歐元" },
  { value: "JPY", label: "JPY 日圓" },
  { value: "GBP", label: "GBP 英鎊" },
  { value: "HKD", label: "HKD 港幣" },
  { value: "CNY", label: "CNY 人民幣" },
  { value: "AUD", label: "AUD 澳幣" },
  { value: "SGD", label: "SGD 新幣" },
];

const LINK_TYPE_OPTIONS: WarmSelectOption[] = [
  { value: "asset", label: "連結 Firefly 資產帳戶（推薦・自動帶入月底本金）" },
  { value: "expense", label: "連結 Firefly 費用帳戶（僅作累計投入參考）" },
  { value: "none", label: "不連結 Firefly（純手動填寫市值與本金）" },
];

interface InvestmentAccountFormProps {
  initial?: InvestmentAccountResponse | null;
  fireflyAssets: FireflyAccountPreview[];
  fireflyExpenses: FireflyAccountPreview[];
  saving: boolean;
  onSubmit: (payload: InvestmentAccountCreate) => Promise<void>;
  onCancel: () => void;
}

export const InvestmentAccountForm: React.FC<InvestmentAccountFormProps> = ({
  initial,
  fireflyAssets,
  fireflyExpenses,
  saving,
  onSubmit,
  onCancel,
}) => {
  const [name, setName] = useState(initial?.name ?? "");
  const [linkType, setLinkType] = useState<FireflyAccountLinkType>(
    initial?.firefly_account_type ?? "asset"
  );
  const [ffId, setFfId] = useState(initial?.firefly_account_id ?? "");
  const [currency, setCurrency] = useState(initial?.currency ?? "TWD");
  const [error, setError] = useState<string | null>(null);

  const candidateAccounts = linkType === "expense" ? fireflyExpenses : fireflyAssets;
  const selectedFf = useMemo(
    () => candidateAccounts.find((a) => a.id === ffId) ?? null,
    [candidateAccounts, ffId]
  );

  const ffOptions: WarmSelectOption[] = useMemo(
    () =>
      candidateAccounts.map((a) => ({
        value: a.id,
        label: `${a.name} (${a.currency_code} · 餘額 ${a.current_balance.toLocaleString()})`,
        description:
          a.account_type === "asset"
            ? a.include_net_worth
              ? "已計入 Firefly 淨資產（自動防重複計算）"
              : "未計入 Firefly 淨資產（將計入全額市值）"
            : "費用帳戶不計入 Firefly 淨資產",
      })),
    [candidateAccounts]
  );

  const currencyLocked = linkType === "asset" && selectedFf !== null;

  const handleLinkTypeChange = (next: string) => {
    const typed = next as FireflyAccountLinkType;
    setLinkType(typed);
    setFfId("");
  };

  const handleFfAccountChange = (nextId: string) => {
    setFfId(nextId);
    const hit = candidateAccounts.find((a) => a.id === nextId);
    if (hit) {
      if (!name.trim()) setName(hit.name);
      if (linkType === "asset") setCurrency(hit.currency_code.toUpperCase());
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setError("請輸入投資帳戶名稱（例如：台股證券、美股複委託）");
      return;
    }
    if (linkType !== "none" && !ffId) {
      setError("請選擇要連結的 Firefly 帳戶，或改選「不連結 Firefly」");
      return;
    }
    setError(null);
    try {
      await onSubmit({
        name: name.trim(),
        currency: currencyLocked && selectedFf ? selectedFf.currency_code : currency,
        firefly_account_type: linkType,
        firefly_account_id: linkType === "none" ? null : ffId,
        firefly_account_name: linkType === "none" ? null : selectedFf?.name ?? initial?.firefly_account_name ?? null,
        included_in_firefly_net_worth: linkType === "asset" ? Boolean(selectedFf?.include_net_worth) : false,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  return (
    <form
      onSubmit={(e) => void handleSubmit(e)}
      className="p-3.5 rounded-2xl border border-dashed border-[#D97757]/40 bg-[var(--wasat-surface-muted)]/60 space-y-3 text-xs"
    >
      <div className="flex items-center justify-between">
        <span className="font-bold text-[var(--wasat-text)]">
          {initial ? "編輯投資帳戶" : "新增投資帳戶"}
        </span>
        <button
          type="button"
          onClick={onCancel}
          className="p-1 rounded-lg text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
          aria-label="取消"
        >
          <X className="w-3.5 h-3.5" />
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
        <label className="space-y-1">
          <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">帳戶名稱</span>
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="例如：台股證券 / 美股複委託"
            className="w-full px-3 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] text-[var(--wasat-text)] outline-none focus:border-[#D97757]"
          />
        </label>

        <div className="space-y-1">
          <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">
            幣別 {currencyLocked ? "（自動繼承 Firefly）" : ""}
          </span>
          <WarmSelect
            value={currencyLocked && selectedFf ? selectedFf.currency_code : currency}
            options={CURRENCY_OPTIONS}
            onChange={setCurrency}
            disabled={currencyLocked}
            className="w-full"
          />
        </div>
      </div>

      <div className="space-y-1">
        <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">Firefly III 本金連結方式</span>
        <WarmSelect
          value={linkType}
          options={LINK_TYPE_OPTIONS}
          onChange={handleLinkTypeChange}
          className="w-full"
        />
      </div>

      {linkType !== "none" && (
        <div className="space-y-1">
          <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">
            對應 Firefly {linkType === "asset" ? "資產" : "費用"}帳戶
          </span>
          <WarmSelect
            value={ffId}
            options={ffOptions}
            onChange={handleFfAccountChange}
            placeholder={ffOptions.length > 0 ? "選擇 Firefly 帳戶…" : "目前無法取得 Firefly 帳戶清單"}
            className="w-full"
            searchable={ffOptions.length >= 6}
          />
        </div>
      )}

      {linkType === "expense" && (
        <div className="flex items-start gap-2 p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/25 text-[11px] text-amber-800 dark:text-amber-300">
          <AlertTriangle className="w-3.5 h-3.5 mt-0.5 shrink-0" />
          <span>
            建議在 Firefly III 以「資產帳戶轉帳」記錄買股本金最為精準；費用帳戶不計入 Firefly 淨值，若有賣股建議以快照「修正本金」調整。
          </span>
        </div>
      )}

      {error && (
        <div className="text-[11px] font-semibold text-rose-600 dark:text-rose-400">{error}</div>
      )}

      <div className="flex justify-end gap-2 pt-1">
        <button
          type="button"
          onClick={onCancel}
          className="px-3 py-1.5 rounded-xl border border-[var(--wasat-border)] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] font-semibold"
        >
          取消
        </button>
        <button
          type="submit"
          disabled={saving}
          className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white font-bold disabled:opacity-50"
        >
          <Check className="w-3.5 h-3.5" />
          <span>{saving ? "儲存中…" : "儲存帳戶"}</span>
        </button>
      </div>
    </form>
  );
};
