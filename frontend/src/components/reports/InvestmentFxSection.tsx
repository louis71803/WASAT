import React, { useEffect, useState } from "react";
import { AlertTriangle, Check, RefreshCw } from "lucide-react";
import { investmentsApi, type FxRatesResponse } from "@/api/investments";

interface InvestmentFxSectionProps {
  onUpdated: () => void;
}

const DISPLAY_CURRENCIES = ["USD", "EUR", "JPY", "GBP", "CNY", "HKD", "AUD", "SGD"];

export const InvestmentFxSection: React.FC<InvestmentFxSectionProps> = ({ onUpdated }) => {
  const [fx, setFx] = useState<FxRatesResponse | null>(null);
  const [draftOverrides, setDraftOverrides] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const syncFromResponse = (data: FxRatesResponse) => {
    setFx(data);
    setDraftOverrides({ ...data.manual_overrides });
  };

  useEffect(() => {
    let active = true;
    investmentsApi
      .getFxRates(false)
      .then((res) => {
        if (active) syncFromResponse(res);
      })
      .catch(() => null)
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleRefresh = async () => {
    setRefreshing(true);
    setNotice(null);
    try {
      const res = await investmentsApi.getFxRates(true);
      syncFromResponse(res);
      setNotice(res.is_stale ? "目前無法連上外部匯率源，已沿用上次快取匯率。" : "已更新最新參考匯率！");
      onUpdated();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "匯率更新失敗");
    } finally {
      setRefreshing(false);
    }
  };

  const handleSave = async () => {
    setSaving(true);
    setNotice(null);
    try {
      const payload: Record<string, string | null> = {};
      for (const [k, v] of Object.entries(draftOverrides)) {
        const trimmed = v.trim();
        payload[k] = trimmed ? trimmed : null;
      }
      const res = await investmentsApi.updateFxRatesOverride(payload);
      syncFromResponse(res);
      setNotice("手動參考匯率已儲存（留空幣別已恢復線上自動匯率）。");
      onUpdated();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "儲存失敗，請確認匯率為正數。");
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <div className="py-8 text-center text-xs text-[var(--wasat-text-muted)]">讀取匯率資料中…</div>;
  }

  const base = fx?.base_currency ?? "TWD";
  const codes = Array.from(
    new Set([
      ...DISPLAY_CURRENCIES,
      ...Object.keys(fx?.rates_to_base ?? {}),
      ...Object.keys(draftOverrides),
    ])
  ).filter((c) => c !== base);

  return (
    <div className="space-y-3 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2 p-3 rounded-2xl bg-[var(--wasat-surface-muted)]/60 border border-[var(--wasat-border)]">
        <div className="space-y-0.5">
          <div className="font-bold text-[var(--wasat-text)]">
            本位幣：<span className="font-mono text-[#D97757] dark:text-[#E88D6D]">{base}</span>
            <span className="ml-2 text-[11px] font-normal text-[var(--wasat-text-muted)]">
              （來源：{fx?.source ?? "none"} · 12 小時自動快取）
            </span>
          </div>
          <div className="text-[11px] text-[var(--wasat-text-muted)] font-mono">
            最後更新：{fx?.fetched_at ? fx.fetched_at.slice(0, 16).replace("T", " ") : "尚無線上快取"}
          </div>
        </div>

        <button
          type="button"
          onClick={() => void handleRefresh()}
          disabled={refreshing}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:bg-[var(--wasat-surface-muted)] font-bold transition disabled:opacity-50"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? "animate-spin" : ""}`} />
          <span>立即更新線上匯率</span>
        </button>
      </div>

      {fx?.is_stale && (
        <div className="flex items-center gap-2 p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/25 text-[11px] text-amber-800 dark:text-amber-300">
          <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
          <span>目前使用離線備援快取或手動匯率；所有折合計算均由後端 Python 精算完成。</span>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
        {codes.map((code) => {
          const autoRate = fx?.rates_to_base[code];
          const manualVal = draftOverrides[code] ?? "";
          return (
            <div
              key={code}
              className="p-2.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] flex items-center justify-between gap-2"
            >
              <div>
                <div className="font-bold font-mono text-[var(--wasat-text)]">1 {code}</div>
                <div className="text-[10px] text-[var(--wasat-text-muted)] font-mono">
                  {autoRate ? `≈ ${Number(autoRate).toFixed(4)} ${base}` : "尚無線上匯率"}
                </div>
              </div>
              <div className="flex items-center gap-1.5">
                <input
                  type="text"
                  inputMode="decimal"
                  value={manualVal}
                  onChange={(e) =>
                    setDraftOverrides((prev) => ({ ...prev, [code]: e.target.value }))
                  }
                  placeholder="手動覆寫"
                  className="w-24 px-2.5 py-1 rounded-lg border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/40 text-right font-mono text-xs text-[var(--wasat-text)] outline-none focus:border-[#D97757]"
                />
                <span className="text-[10px] font-mono text-[var(--wasat-text-muted)]">{base}</span>
              </div>
            </div>
          );
        })}
      </div>

      {notice && (
        <div className="p-2.5 rounded-xl bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D] text-[11px] font-semibold">
          {notice}
        </div>
      )}

      <div className="flex justify-end">
        <button
          type="button"
          onClick={() => void handleSave()}
          disabled={saving}
          className="flex items-center gap-1.5 px-4 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white font-bold shadow-sm disabled:opacity-50"
        >
          <Check className="w-3.5 h-3.5" />
          <span>{saving ? "儲存中…" : "儲存手動參考匯率"}</span>
        </button>
      </div>
    </div>
  );
};
