import React, { useEffect, useState } from "react";
import {
  webRadarApi,
  type WebRadarConfigResponse,
  type WebRadarTestResponse,
  type WebSearchProvider,
} from "@/api/webRadar";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";
import { WebInterestSeedsSection } from "@/components/settings/WebInterestSeedsSection";
import { CheckCircle, ChevronDown, Globe, RotateCw, Save, ShieldCheck, XCircle } from "lucide-react";

const PROVIDER_OPTIONS: WarmSelectOption[] = [
  { value: "rss_only", label: "免費標準新聞與 RSS（免金鑰，開箱即用）" },
  { value: "tavily", label: "Tavily 全網與社群搜尋（推薦，免費額度）" },
  { value: "brave", label: "Brave Search 搜尋" },
  { value: "searxng", label: "自架 SearXNG（進階選配）" },
];

interface Props {
  onConfigChange?: (cfg: WebRadarConfigResponse) => void;
}

const parseRssLines = (raw: string): string[] =>
  raw.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);

export const WebRadarPanel: React.FC<Props> = ({ onConfigChange }) => {
  const [loading, setLoading] = useState(true);
  const [enabled, setEnabled] = useState(false);
  const [provider, setProvider] = useState<WebSearchProvider>("rss_only");
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [apiKeyMasked, setApiKeyMasked] = useState("");
  const [hasApiKey, setHasApiKey] = useState(false);
  const [searxngUrl, setSearxngUrl] = useState("");
  const [rssText, setRssText] = useState("");
  const [blockedCount, setBlockedCount] = useState(0);
  const [proactiveShareEnabled, setProactiveShareEnabled] = useState(false);
  const [weeklyShareCap, setWeeklyShareCap] = useState(3);
  const [rssOpen, setRssOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<WebRadarTestResponse | null>(null);
  const [saveMsg, setSaveMsg] = useState<{ text: string; isErr: boolean } | null>(null);

  const applyConfig = (cfg: WebRadarConfigResponse) => {
    setEnabled(cfg.enabled);
    setProvider(cfg.provider);
    setApiKeyMasked(cfg.api_key_masked);
    setHasApiKey(cfg.has_api_key);
    setSearxngUrl(cfg.searxng_url);
    setRssText(cfg.custom_rss_urls.join("\n"));
    setBlockedCount(cfg.firewall_blocked_count);
    setProactiveShareEnabled(cfg.proactive_share_enabled);
    setWeeklyShareCap(cfg.weekly_share_cap);
    onConfigChange?.(cfg);
  };

  useEffect(() => {
    webRadarApi.getConfig().then(applyConfig).catch((err: unknown) => console.error(err)).finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSaveMsg(null);
    try {
      const updated = await webRadarApi.updateConfig({
        enabled, provider, api_key: apiKeyInput.trim() || undefined,
        searxng_url: searxngUrl.trim(), custom_rss_urls: parseRssLines(rssText),
        proactive_share_enabled: proactiveShareEnabled, weekly_share_cap: weeklyShareCap,
      });
      setApiKeyInput("");
      applyConfig(updated);
      setSaveMsg({ text: "連網搜尋與防火牆設定已儲存！", isErr: false });
    } catch (err: unknown) {
      setSaveMsg({ text: `儲存失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      setTestResult(await webRadarApi.testSearch({
        provider, api_key: apiKeyInput.trim() || undefined,
        searxng_url: searxngUrl.trim(), custom_rss_urls: parseRssLines(rssText),
      }));
    } catch (err: unknown) {
      setTestResult({ ok: false, provider, result_count: 0, latency_ms: 0, sample_title: "", message: err instanceof Error ? err.message : String(err) });
    } finally {
      setTesting(false);
    }
  };

  if (loading) {
    return <div className="py-4 text-center text-xs text-[var(--wasat-text-muted)]">載入連網搜尋設定中…</div>;
  }

  return (
    <div>
      <form onSubmit={handleSave} className="space-y-3.5 text-xs">
      <label className="flex items-start justify-between gap-3 p-3 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] cursor-pointer">
        <div className="min-w-0">
          <div className="font-bold text-[var(--wasat-text)] flex items-center gap-1.5">
            <Globe className="w-3.5 h-3.5 text-[#4F8A6E] dark:text-[#6EB08F]" />
            <span>🌐 啟用連網即時查證</span>
          </div>
          <p className="text-[11px] text-[var(--wasat-text-muted)] mt-0.5">
            開啟後，對話中詢問最新資訊、社群話題或貼上網址時會自動查證。
          </p>
        </div>
        <input
          type="checkbox"
          checked={enabled}
          onChange={(e) => setEnabled(e.target.checked)}
          className="mt-1 h-4 w-4 accent-[#D97757] rounded cursor-pointer shrink-0"
        />
      </label>

      {saveMsg && (
        <div className={`p-2.5 rounded-xl text-xs font-semibold flex items-center gap-2 border ${
          saveMsg.isErr
            ? "bg-rose-50 text-rose-600 border-rose-200 dark:bg-rose-950/50 dark:text-rose-300 dark:border-rose-800"
            : "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800"
        }`}>
          {saveMsg.isErr ? <XCircle className="w-4 h-4 shrink-0" /> : <CheckCircle className="w-4 h-4 shrink-0" />}
          <span>{saveMsg.text}</span>
        </div>
      )}

      <div className="space-y-3">
        <div>
          <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">搜尋引擎層級</label>
          <WarmSelect size="sm" ariaLabel="搜尋引擎層級" value={provider} options={PROVIDER_OPTIONS} onChange={(val) => setProvider(val as WebSearchProvider)} />
        </div>

        {(provider === "tavily" || provider === "brave") && (
          <div>
            <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">
              {provider === "tavily" ? "Tavily API Key" : "Brave Search API Key"}（安全加密儲存，留空保留原值）
            </label>
            <input
              type="password" autoComplete="new-password" value={apiKeyInput}
              onChange={(e) => setApiKeyInput(e.target.value)}
              placeholder={hasApiKey ? `已設定：${apiKeyMasked}（留空不變更）` : "貼上 API Key"}
              className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)]"
            />
            <p className="text-[11px] text-[var(--wasat-text-muted)] mt-1">
              {provider === "tavily"
                ? "前往 app.tavily.com 免費註冊即可取得每月 1,000 次全網與社群搜尋額度。"
                : "前往 api.search.brave.com 申請免費方案即可取得 API 金鑰。"}
            </p>
          </div>
        )}

        {provider === "searxng" && (
          <div>
            <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">SearXNG Base URL</label>
            <input
              type="text" value={searxngUrl} onChange={(e) => setSearxngUrl(e.target.value)}
              placeholder="例如：http://host.docker.internal:8088"
              className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)]"
            />
          </div>
        )}

        <div className="rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)]/70">
          <button type="button" onClick={() => setRssOpen((v) => !v)} className="w-full px-3 py-2 flex items-center justify-between text-[11px] font-semibold text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]">
            <span>自訂 RSS 訂閱網址（選填，相容自架 RSSHub）</span>
            <ChevronDown className={`w-3.5 h-3.5 transition-transform ${rssOpen ? "rotate-180" : ""}`} />
          </button>
          {rssOpen && (
            <div className="px-3 pb-3 pt-1">
              <textarea
                rows={3} value={rssText} onChange={(e) => setRssText(e.target.value)}
                placeholder={"每行一個 http(s):// RSS 或 Atom 網址（上限 15 條）\nhttps://www.reddit.com/r/LocalLLaMA/.rss"}
                className="w-full px-2.5 py-1.5 text-xs font-mono rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)]"
              />
            </div>
          )}
        </div>
      </div>

      <div className="p-2.5 rounded-xl bg-[#EEF5F0] dark:bg-[#1E2E26]/70 border border-[#C8DFD0] dark:border-[#2E4A3C] text-[#35634D] dark:text-[#93C7AB] flex flex-wrap items-center justify-between gap-2 text-[11px]">
        <div className="flex items-start gap-2 min-w-0 flex-1">
          <ShieldCheck className="w-4 h-4 shrink-0 mt-0.5" />
          <span>🛡️ 三層反向防火牆守護中：自動隔離網頁可疑指令、讀網頁同輪鎖定寫入工具並阻斷不明外洩網址</span>
        </div>
        {blockedCount > 0 && (
          <span className="px-2 py-0.5 rounded-full bg-white/80 dark:bg-black/30 font-bold text-[10px] shrink-0">已攔截 {blockedCount} 次</span>
        )}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        <div className="min-w-0">
          {testResult && (
            <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold border ${
              testResult.ok
                ? "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800"
                : "bg-rose-50 text-rose-600 border-rose-200 dark:bg-rose-950/50 dark:text-rose-300 dark:border-rose-800"
            }`}>
              {testResult.ok ? `✓ 找到 ${testResult.result_count} 筆 · ${testResult.latency_ms}ms` : `✕ ${testResult.message}`}
            </span>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <button type="button" onClick={() => void handleTest()} disabled={testing} className="px-3.5 py-2 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:bg-[var(--wasat-surface-muted)] text-xs font-bold flex items-center gap-1.5 disabled:opacity-50">
            <RotateCw className={`w-3.5 h-3.5 ${testing ? "animate-spin" : ""}`} />
            <span>{testing ? "測試中…" : "↻ 測試搜尋"}</span>
          </button>
          <button type="submit" disabled={saving} className="px-4 py-2 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold text-xs flex items-center gap-1.5 shadow-sm disabled:opacity-50 transition-colors">
            <Save className="w-3.5 h-3.5" />
            <span>{saving ? "儲存中…" : "💾 儲存連網設定"}</span>
          </button>
        </div>
      </div>
      </form>
      <WebInterestSeedsSection
        webRadarEnabled={enabled}
        proactiveShareEnabled={proactiveShareEnabled}
        weeklyShareCap={weeklyShareCap}
        onConfigUpdated={applyConfig}
      />
    </div>
  );
};
