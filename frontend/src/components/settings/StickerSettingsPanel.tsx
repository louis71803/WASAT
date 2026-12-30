import React, { useCallback, useEffect, useState } from "react";
import {
  stickersApi,
  type StickerAssetItem,
  type StickerConfigResponse,
  type StickerContentFilter,
  type StickerFrequencyMode,
  type StickerOnlineProvider,
} from "@/api/stickers";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";
import { StickerLibraryGrid } from "@/components/settings/StickerLibraryGrid";
import { CheckCircle, Save, Smile, XCircle } from "lucide-react";

const FREQUENCY_OPTIONS: WarmSelectOption[] = [
  { value: "adaptive", label: "✨ 自動跟隨我的頻率（預設）" },
  { value: "low", label: "低頻（偶爾回應）" },
  { value: "lively", label: "活潑（常常接梗）" },
  { value: "on_demand", label: "僅在我開口要求時" },
  { value: "off", label: "關閉" },
];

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

interface Props {
  onConfigChange?: (cfg: StickerConfigResponse) => void;
}

export const StickerSettingsPanel: React.FC<Props> = ({ onConfigChange }) => {
  const [loading, setLoading] = useState(true);
  const [enabled, setEnabled] = useState(true);
  const [frequencyMode, setFrequencyMode] = useState<StickerFrequencyMode>("adaptive");
  const [autoCollect, setAutoCollect] = useState(true);
  const [onlineProvider, setOnlineProvider] = useState<StickerOnlineProvider>("none");
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [apiKeyMasked, setApiKeyMasked] = useState("");
  const [hasApiKey, setHasApiKey] = useState(false);
  const [contentFilter, setContentFilter] = useState<StickerContentFilter>("medium");
  const [ema, setEma] = useState(0.05);
  const [effectiveTier, setEffectiveTier] = useState("極低頻");
  const [stickers, setStickers] = useState<StickerAssetItem[]>([]);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [notice, setNotice] = useState<{ text: string; isErr: boolean } | null>(null);

  const applyConfig = useCallback(
    (cfg: StickerConfigResponse) => {
      setEnabled(cfg.enabled);
      setFrequencyMode(cfg.frequency_mode);
      setAutoCollect(cfg.auto_collect_enabled);
      setOnlineProvider(cfg.online_provider);
      setApiKeyMasked(cfg.online_api_key_masked);
      setHasApiKey(cfg.has_online_api_key);
      setContentFilter(cfg.online_content_filter);
      setEma(cfg.user_ema);
      setEffectiveTier(cfg.effective_tier);
      onConfigChange?.(cfg);
    },
    [onConfigChange]
  );

  const loadAll = useCallback(async () => {
    try {
      const [cfg, listRes] = await Promise.all([stickersApi.getConfig(), stickersApi.listStickers()]);
      applyConfig(cfg);
      setStickers(listRes.stickers);
      setEma(listRes.ema);
      setEffectiveTier(listRes.effective_tier);
    } catch (err: unknown) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }, [applyConfig]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setNotice(null);
    try {
      const updated = await stickersApi.updateConfig({
        enabled,
        frequency_mode: frequencyMode,
        auto_collect_enabled: autoCollect,
        online_provider: onlineProvider,
        online_api_key: apiKeyInput.trim() || undefined,
        online_content_filter: contentFilter,
      });
      setApiKeyInput("");
      applyConfig(updated);
      setNotice({ text: "貼圖與梗圖互動設定已儲存！", isErr: false });
    } catch (err: unknown) {
      setNotice({ text: `儲存失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setSaving(false);
    }
  };

  const handleUploadFile = async (file: File) => {
    setUploading(true);
    setNotice(null);
    try {
      const created = await stickersApi.uploadSticker(file);
      setStickers((prev) => [created, ...prev]);
      setNotice({ text: `已原圖收錄「${created.filename}」！`, isErr: false });
    } catch (err: unknown) {
      setNotice({ text: `上傳失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await stickersApi.deleteSticker(id);
      setStickers((prev) => prev.filter((s) => s.id !== id));
    } catch (err: unknown) {
      setNotice({ text: `刪除失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    }
  };

  if (loading) {
    return <div className="py-4 text-center text-xs text-[var(--wasat-text-muted)]">載入貼圖與梗圖設定中…</div>;
  }

  return (
    <div className="space-y-4 text-xs">
      <form onSubmit={handleSave} className="space-y-3">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
          <label className="flex items-start justify-between gap-3 p-3 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] cursor-pointer">
            <div className="min-w-0">
              <div className="font-bold text-[var(--wasat-text)] flex items-center gap-1.5">
                <Smile className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
                <span>啟用貼圖與梗圖互動</span>
              </div>
              <p className="text-[11px] text-[var(--wasat-text-muted)] mt-0.5">
                讓夥伴依情緒與節奏自然附帶貼圖或梗圖回覆。
              </p>
            </div>
            <input type="checkbox" checked={enabled} onChange={(e) => setEnabled(e.target.checked)} className="mt-1 h-4 w-4 accent-[#D97757] cursor-pointer shrink-0" />
          </label>

          <label className="flex items-start justify-between gap-3 p-3 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] cursor-pointer">
            <div className="min-w-0">
              <div className="font-bold text-[var(--wasat-text)]">自動收錄我聊天傳的梗圖</div>
              <p className="text-[11px] text-[var(--wasat-text-muted)] mt-0.5">
                保留原畫質與動圖、零內容審查，自動收入本機庫防過期。
              </p>
            </div>
            <input type="checkbox" checked={autoCollect} onChange={(e) => setAutoCollect(e.target.checked)} className="mt-1 h-4 w-4 accent-[#D97757] cursor-pointer shrink-0" />
          </label>
        </div>

        {notice && (
          <div className={`p-2.5 rounded-xl text-xs font-semibold flex items-center gap-2 border ${
            notice.isErr
              ? "bg-rose-50 text-rose-600 border-rose-200 dark:bg-rose-950/50 dark:text-rose-300 dark:border-rose-800"
              : "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800"
          }`}>
            {notice.isErr ? <XCircle className="w-4 h-4 shrink-0" /> : <CheckCircle className="w-4 h-4 shrink-0" />}
            <span>{notice.text}</span>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 items-end">
          <div>
            <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">發圖頻率模式</label>
            <WarmSelect size="sm" ariaLabel="發圖頻率模式" value={frequencyMode} options={FREQUENCY_OPTIONS} onChange={(v) => setFrequencyMode(v as StickerFrequencyMode)} />
          </div>
          <div className="flex items-center justify-between px-3 py-2 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/60 text-[11px]">
            <span className="text-[var(--wasat-text-muted)]">目前節奏：{effectiveTier}</span>
            <span className="font-mono font-bold text-[#D97757] dark:text-[#E88D6D]">EMA {ema.toFixed(2)}</span>
          </div>
        </div>

        <div className="space-y-2.5">
          <div>
            <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">線上 GIF 來源（選配）</label>
            <WarmSelect size="sm" ariaLabel="線上 GIF 來源" value={onlineProvider} options={ONLINE_PROVIDER_OPTIONS} onChange={(v) => setOnlineProvider(v as StickerOnlineProvider)} />
          </div>

          {onlineProvider !== "none" && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div>
                <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">
                  {onlineProvider === "giphy" ? "GIPHY" : "Klipy"} API Key（留空保留原值）
                </label>
                <input
                  type="password"
                  autoComplete="new-password"
                  value={apiKeyInput}
                  onChange={(e) => setApiKeyInput(e.target.value)}
                  placeholder={hasApiKey ? `已設定：${apiKeyMasked}（留空不變更）` : "貼上 API Key"}
                  className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)]"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">內容過濾分級（使用者自控）</label>
                <WarmSelect size="sm" ariaLabel="內容過濾分級" value={contentFilter} options={CONTENT_FILTER_OPTIONS} onChange={(v) => setContentFilter(v as StickerContentFilter)} />
              </div>
            </div>
          )}
        </div>

        <div className="flex justify-end">
          <button type="submit" disabled={saving} className="px-4 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold text-xs flex items-center gap-1.5 shadow-sm disabled:opacity-50 transition-colors">
            <Save className="w-3.5 h-3.5" />
            <span>{saving ? "儲存中…" : "儲存貼圖設定"}</span>
          </button>
        </div>
      </form>

      <StickerLibraryGrid
        stickers={stickers}
        uploading={uploading}
        onUploadFile={(f) => void handleUploadFile(f)}
        onDeleteSticker={(id) => void handleDelete(id)}
      />
    </div>
  );
};
