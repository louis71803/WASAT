import React, { useCallback, useEffect, useState } from "react";
import {
  stickersApi,
  type StickerAssetItem,
  type StickerConfigResponse,
  type StickerContentFilter,
  type StickerFrequencyMode,
  type StickerOnlineProvider,
  type StickerOnlineTestResponse,
} from "@/api/stickers";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";
import { StickerLibraryGrid } from "@/components/settings/StickerLibraryGrid";
import { StickerOnlineGifDrawer } from "@/components/settings/StickerOnlineGifDrawer";
import { CheckCircle, Save, XCircle } from "lucide-react";

const FREQUENCY_OPTIONS: WarmSelectOption[] = [
  { value: "adaptive", label: "自動跟隨我的頻率（預設）" },
  { value: "low", label: "低頻（偶爾回應）" },
  { value: "lively", label: "活潑（常常接梗）" },
  { value: "on_demand", label: "僅在我開口要求時" },
  { value: "off", label: "關閉" },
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
  const [stickers, setStickers] = useState<StickerAssetItem[]>([]);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [testingOnline, setTestingOnline] = useState(false);
  const [lastOnlineError, setLastOnlineError] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<StickerOnlineTestResponse | null>(null);
  const [notice, setNotice] = useState<{ text: string; isErr: boolean } | null>(null);

  const applyConfig = useCallback((cfg: StickerConfigResponse) => {
    setEnabled(cfg.enabled);
    setFrequencyMode(cfg.frequency_mode);
    setAutoCollect(cfg.auto_collect_enabled);
    setOnlineProvider(cfg.online_provider);
    setApiKeyMasked(cfg.online_api_key_masked);
    setHasApiKey(cfg.has_online_api_key);
    setContentFilter(cfg.online_content_filter);
    setLastOnlineError(cfg.last_online_error ?? null);
    onConfigChange?.(cfg);
  }, [onConfigChange]);

  useEffect(() => {
    Promise.all([stickersApi.getConfig(), stickersApi.listStickers()])
      .then(([cfg, listRes]) => {
        applyConfig(cfg);
        setStickers(listRes.stickers);
      })
      .catch((err: unknown) => console.error(err))
      .finally(() => setLoading(false));
  }, [applyConfig]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setNotice(null);
    try {
      const updated = await stickersApi.updateConfig({
        enabled, frequency_mode: frequencyMode, auto_collect_enabled: autoCollect,
        online_provider: onlineProvider, online_api_key: apiKeyInput.trim() || undefined,
        online_content_filter: contentFilter,
      });
      setApiKeyInput("");
      applyConfig(updated);
      setNotice({ text: "貼圖與梗圖互動設定已儲存！", isErr: false });
    } catch (err: unknown) {
      setNotice({ text: `儲存失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally { setSaving(false); }
  };

  const handleTestOnline = async () => {
    setTestingOnline(true);
    setTestResult(null);
    try {
      const res = await stickersApi.testOnline({
        provider: onlineProvider, api_key: apiKeyInput.trim() || undefined, content_filter: contentFilter,
      });
      setTestResult(res);
      if (res.ok) setLastOnlineError(null);
    } catch (err: unknown) {
      setTestResult({ ok: false, provider: onlineProvider, latency_ms: 0, sample_url: null, sample_title: "", message: err instanceof Error ? err.message : String(err) });
    } finally { setTestingOnline(false); }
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
    } finally { setUploading(false); }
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
    <div className="space-y-3.5 text-xs">
      <form onSubmit={handleSave} className="space-y-3">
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

        <div>
          <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">發圖頻率模式</label>
          <WarmSelect size="sm" ariaLabel="發圖頻率模式" value={frequencyMode} options={FREQUENCY_OPTIONS} onChange={(v) => setFrequencyMode(v as StickerFrequencyMode)} />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-0.5">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <label className="flex items-center gap-2 text-xs font-bold cursor-pointer">
              <input type="checkbox" checked={enabled} onChange={(e) => setEnabled(e.target.checked)} className="h-4 w-4 accent-[#D97757] rounded cursor-pointer shrink-0" />
              <span>啟用貼圖與梗圖互動</span>
            </label>
            <label className="flex items-center gap-2 text-xs font-bold cursor-pointer">
              <input type="checkbox" checked={autoCollect} onChange={(e) => setAutoCollect(e.target.checked)} className="h-4 w-4 accent-[#D97757] rounded cursor-pointer shrink-0" />
              <span>自動收錄聊天梗圖</span>
            </label>
          </div>
          <button type="submit" disabled={saving} className="px-4 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold text-xs flex items-center gap-1.5 shadow-sm disabled:opacity-50 transition-colors">
            <Save className="w-3.5 h-3.5" />
            <span>{saving ? "儲存中…" : "儲存貼圖設定"}</span>
          </button>
        </div>
      </form>

      <div className="space-y-2">
        <StickerOnlineGifDrawer
          onlineProvider={onlineProvider}
          apiKeyInput={apiKeyInput}
          apiKeyMasked={apiKeyMasked}
          hasApiKey={hasApiKey}
          contentFilter={contentFilter}
          testingOnline={testingOnline}
          lastOnlineError={lastOnlineError}
          testResult={testResult}
          onProviderChange={setOnlineProvider}
          onApiKeyChange={setApiKeyInput}
          onContentFilterChange={setContentFilter}
          onTestOnline={() => void handleTestOnline()}
        />
        <StickerLibraryGrid stickers={stickers} uploading={uploading} onUploadFile={(f) => void handleUploadFile(f)} onDeleteSticker={(id) => void handleDelete(id)} />
      </div>
    </div>
  );
};
