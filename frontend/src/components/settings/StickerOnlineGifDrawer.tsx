import React from "react";
import type {
  StickerContentFilter,
  StickerOnlineProvider,
  StickerOnlineTestResponse,
} from "@/api/stickers";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";
import { SettingsAccordionItem } from "@/components/settings/SettingsAccordionItem";
import { AlertTriangle, CheckCircle, RefreshCw, XCircle } from "lucide-react";

const ONLINE_PROVIDER_OPTIONS: WarmSelectOption[] = [
  { value: "none", label: "僅使用本機與收錄梗圖（預設）" },
  { value: "giphy", label: "GIPHY（選配線上 GIF）" },
  { value: "klipy", label: "Klipy（選配線上 GIF）" },
];

const CONTENT_FILTER_OPTIONS: WarmSelectOption[] = [
  { value: "off", label: "不限制 (off)" },
  { value: "medium", label: "適中 (medium)" },
  { value: "strict", label: "嚴格 (strict)" },
];

const FILTER_BADGE_LABELS: Record<StickerContentFilter, string> = {
  off: "不限制",
  medium: "適中",
  strict: "嚴格",
};

interface StickerOnlineGifDrawerProps {
  onlineProvider: StickerOnlineProvider;
  apiKeyInput: string;
  apiKeyMasked: string;
  hasApiKey: boolean;
  contentFilter: StickerContentFilter;
  testingOnline: boolean;
  lastOnlineError: string | null;
  testResult: StickerOnlineTestResponse | null;
  onProviderChange: (provider: StickerOnlineProvider) => void;
  onApiKeyChange: (value: string) => void;
  onContentFilterChange: (filter: StickerContentFilter) => void;
  onTestOnline: () => void;
}

export const StickerOnlineGifDrawer: React.FC<StickerOnlineGifDrawerProps> = ({
  onlineProvider,
  apiKeyInput,
  apiKeyMasked,
  hasApiKey,
  contentFilter,
  testingOnline,
  lastOnlineError,
  testResult,
  onProviderChange,
  onApiKeyChange,
  onContentFilterChange,
  onTestOnline,
}) => {
  const onlineBadge =
    onlineProvider === "none"
      ? "僅本機"
      : `${onlineProvider === "giphy" ? "GIPHY" : "Klipy"} · ${FILTER_BADGE_LABELS[contentFilter]}`;
  const showOnlineErr = Boolean(lastOnlineError && (!testResult || !testResult.ok));

  return (
    <SettingsAccordionItem
      compact
      title="線上 GIF 來源與內容分級"
      badge={onlineBadge}
      badgeTone={onlineProvider === "none" ? "muted" : showOnlineErr ? "warning" : "accent"}
    >
      <div className="space-y-2.5">
        <div>
          <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">
            線上 GIF 來源
          </label>
          <WarmSelect
            size="sm"
            ariaLabel="線上 GIF 來源"
            value={onlineProvider}
            options={ONLINE_PROVIDER_OPTIONS}
            onChange={(v) => onProviderChange(v as StickerOnlineProvider)}
          />
        </div>

        {onlineProvider !== "none" && (
          <>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div>
                <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">
                  {onlineProvider === "giphy" ? "GIPHY" : "Klipy"} API Key（留空保留原值）
                </label>
                <input
                  type="password"
                  autoComplete="new-password"
                  value={apiKeyInput}
                  onChange={(e) => onApiKeyChange(e.target.value)}
                  placeholder={hasApiKey ? `已設定：${apiKeyMasked}（留空不變更）` : "貼上 API Key"}
                  className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)]"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">
                  內容過濾分級（使用者自控）
                </label>
                <WarmSelect
                  size="sm"
                  ariaLabel="內容過濾分級"
                  value={contentFilter}
                  options={CONTENT_FILTER_OPTIONS}
                  onChange={(v) => onContentFilterChange(v as StickerContentFilter)}
                />
              </div>
            </div>

            <div className="flex justify-end">
              <button
                type="button"
                onClick={onTestOnline}
                disabled={testingOnline}
                className="px-3 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:bg-[var(--wasat-surface-muted)] text-[var(--wasat-text)] font-semibold text-xs flex items-center gap-1.5 disabled:opacity-50 transition-colors"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${testingOnline ? "animate-spin" : ""}`} />
                <span>{testingOnline ? "測試中…" : "測試線上 GIF"}</span>
              </button>
            </div>

            {showOnlineErr && (
              <div className="px-3 py-2 rounded-xl border border-amber-200 dark:border-amber-800/70 bg-amber-50/80 dark:bg-amber-950/35 text-amber-800 dark:text-amber-300 text-[11px] flex items-center gap-2">
                <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                <span className="truncate">最近一次線上 GIF 異常：{lastOnlineError}</span>
              </div>
            )}

            {testResult && (
              <div
                className={`px-3 py-2 rounded-xl border text-[11px] flex items-center justify-between gap-3 ${
                  testResult.ok
                    ? "bg-emerald-50/80 text-emerald-700 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800"
                    : "bg-rose-50/80 text-rose-600 border-rose-200 dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-800"
                }`}
              >
                <div className="flex items-center gap-2 min-w-0">
                  {testResult.ok ? <CheckCircle className="w-3.5 h-3.5 shrink-0" /> : <XCircle className="w-3.5 h-3.5 shrink-0" />}
                  <span className="font-semibold truncate">{testResult.message}</span>
                </div>
                {testResult.ok && testResult.sample_url && (
                  <img
                    src={testResult.sample_url}
                    alt={testResult.sample_title || "GIF 測試預覽"}
                    className="w-12 h-12 rounded-lg object-cover border border-emerald-200/80 dark:border-emerald-800 shrink-0"
                  />
                )}
              </div>
            )}
          </>
        )}
      </div>
    </SettingsAccordionItem>
  );
};
