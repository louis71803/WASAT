import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, Brain, CheckCircle2, XCircle } from "lucide-react";
import {
  semanticMemoryApi,
  type EmbeddingSourceMode,
  type SemanticMemoryStatusResponse,
  type SemanticTestResponse,
} from "@/api/semanticMemory";
import { settingsApi, type LLMProviderResponse } from "@/api/settings";
import { SemanticMemoryActionsBar } from "./SemanticMemoryActionsBar";
import { SemanticMemoryConfigFields } from "./SemanticMemoryConfigFields";

export const SemanticMemoryPanel: React.FC = () => {
  const [status, setStatus] = useState<SemanticMemoryStatusResponse | null>(null);
  const [providers, setProviders] = useState<LLMProviderResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [reindexing, setReindexing] = useState(false);
  const [clearing, setClearing] = useState(false);

  const [enabled, setEnabled] = useState(false);
  const [autoRecallEnabled, setAutoRecallEnabled] = useState(false);
  const [autoRecallTopK, setAutoRecallTopK] = useState(3);
  const [autoRecallMinScore, setAutoRecallMinScore] = useState(0.55);
  const [sourceMode, setSourceMode] = useState<EmbeddingSourceMode>("provider");
  const [providerId, setProviderId] = useState<number | null>(null);
  const [embeddingModel, setEmbeddingModel] = useState("");
  const [customBaseUrl, setCustomBaseUrl] = useState("");
  const [customApiKey, setCustomApiKey] = useState("");
  const [testResult, setTestResult] = useState<SemanticTestResponse | null>(null);
  const [feedback, setFeedback] = useState<{ text: string; isErr: boolean } | null>(null);

  const syncFromStatus = (res: SemanticMemoryStatusResponse) => {
    setStatus(res);
    setEnabled(res.enabled);
    setAutoRecallEnabled(res.auto_recall_enabled);
    setAutoRecallTopK(res.auto_recall_top_k);
    setAutoRecallMinScore(res.auto_recall_min_score);
    setSourceMode(res.source_mode);
    setProviderId(res.provider_id);
    setEmbeddingModel(res.embedding_model);
    setCustomBaseUrl(res.custom_base_url);
  };

  const loadAll = useCallback(async () => {
    try {
      const [st, provs] = await Promise.all([
        semanticMemoryApi.getStatus(),
        settingsApi.listProviders(),
      ]);
      syncFromStatus(st);
      setProviders(provs);
    } catch (err) {
      setFeedback({ text: `讀取語意記憶設定失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const resolvedProviderId =
    providerId ?? providers.find((p) => p.is_active)?.id ?? providers[0]?.id;

  const handleToggleEnabled = async (nextVal: boolean) => {
    setEnabled(nextVal);
    setSaving(true);
    setFeedback(null);
    try {
      syncFromStatus(await semanticMemoryApi.updateConfig({ enabled: nextVal }));
    } catch (err) {
      setFeedback({ text: `切換開關失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setSaving(false);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setFeedback(null);
    try {
      const trimmedKey = customApiKey.trim();
      const updated = await semanticMemoryApi.updateConfig({
        enabled,
        auto_recall_enabled: autoRecallEnabled,
        auto_recall_top_k: autoRecallTopK,
        auto_recall_min_score: autoRecallMinScore,
        source_mode: sourceMode,
        provider_id: sourceMode === "provider" ? resolvedProviderId : undefined,
        embedding_model: embeddingModel,
        custom_base_url: customBaseUrl,
        custom_api_key: trimmedKey || undefined,
      });
      setCustomApiKey("");
      syncFromStatus(updated);
      setFeedback({ text: "語意向量記憶設定已安全儲存！", isErr: false });
    } catch (err) {
      setFeedback({ text: `儲存失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const trimmedKey = customApiKey.trim();
      const res = await semanticMemoryApi.testConnection({
        source_mode: sourceMode,
        provider_id: sourceMode === "provider" ? resolvedProviderId : undefined,
        embedding_model: embeddingModel,
        custom_base_url: customBaseUrl,
        custom_api_key: trimmedKey || undefined,
      });
      setTestResult(res);
    } catch (err) {
      setTestResult({ ok: false, dimensions: null, latency_ms: 0, message: err instanceof Error ? err.message : String(err) });
    } finally {
      setTesting(false);
    }
  };

  const handleReindex = async (fullRebuild: boolean) => {
    if (fullRebuild && !window.confirm("確定要清空並重建全部對話與日記向量索引嗎？")) return;
    setReindexing(true);
    setFeedback(null);
    try {
      const res = await semanticMemoryApi.reindex(fullRebuild);
      await loadAll();
      setFeedback(
        res.errors.length > 0
          ? { text: `索引部分失敗：已建對話 ${res.indexed_messages} / 日記 ${res.indexed_diaries} 筆（${res.errors[0]}）`, isErr: true }
          : { text: `${fullRebuild ? "重建" : "補建"}完成！新增對話 ${res.indexed_messages} 筆、日記 ${res.indexed_diaries} 筆（略過 ${res.skipped} 筆）。`, isErr: false }
      );
    } catch (err) {
      setFeedback({ text: `索引作業失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setReindexing(false);
    }
  };

  const handleClear = async () => {
    if (!window.confirm("確定要清空所有語意向量索引嗎？（原始對話與日記不會受影響）")) return;
    setClearing(true);
    setFeedback(null);
    try {
      const res = await semanticMemoryApi.clearIndex();
      await loadAll();
      setFeedback({ text: `已清空 ${res.deleted} 筆語意向量索引。`, isErr: false });
    } catch (err) {
      setFeedback({ text: `清空失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setClearing(false);
    }
  };

  if (loading) {
    return (
      <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 text-xs text-slate-400">
        載入語意向量記憶設定中...
      </div>
    );
  }

  return (
    <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-sm font-extrabold flex items-center gap-2">
              <Brain className="w-4 h-4 text-violet-500" />
              語意向量記憶（L2 Hybrid Search）
            </h2>
            {status?.sqlite_vec_available ? (
              <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300 font-bold">
                ⚡ sqlite-vec C 加速
              </span>
            ) : (
              <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300 font-bold">
                🪶 內建輕量向量引擎
              </span>
            )}
          </div>
          <p className="text-[11px] text-slate-500 mt-0.5">
            整合 FTS5 關鍵字與 OpenAI 相容 Embedding 餘弦檢索（RRF 混合排序），支援對話與日記跨語意召回
          </p>
        </div>

        <label className="flex items-center gap-2 text-xs font-bold cursor-pointer">
          <input
            type="checkbox"
            checked={enabled}
            disabled={saving}
            onChange={(e) => handleToggleEnabled(e.target.checked)}
            className="w-4 h-4 rounded text-indigo-600 cursor-pointer"
          />
          <span>啟用語意向量記憶（L2 Hybrid Search）</span>
        </label>
      </div>

      {status && status.mismatched_count > 0 && (
        <div className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-200 text-xs flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>
            偵測到 {status.mismatched_count} 筆向量索引與目前模型「{status.embedding_model || "未設定"}」不符，建議點擊「重建全部索引」以確保維度對齊。
          </span>
        </div>
      )}

      {status?.last_error && (
        <div className="p-2.5 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-600 dark:text-rose-300 text-[11px] font-mono flex items-center gap-2">
          <XCircle className="w-4 h-4 shrink-0" />
          <span>最近索引錯誤：{status.last_error}</span>
        </div>
      )}

      {testResult && (
        <div className={`p-2.5 rounded-xl text-xs font-mono flex items-center gap-2 ${testResult.ok ? "bg-emerald-50 text-emerald-700 border border-emerald-200" : "bg-rose-50 text-rose-600 border border-rose-200"}`}>
          {testResult.ok ? <CheckCircle2 className="w-4 h-4 shrink-0" /> : <XCircle className="w-4 h-4 shrink-0" />}
          <span>{testResult.message}</span>
        </div>
      )}

      {feedback && (
        <div className={`p-2.5 rounded-xl text-xs font-semibold flex items-center gap-2 ${feedback.isErr ? "bg-rose-50 text-rose-600 border border-rose-200" : "bg-emerald-50 text-emerald-600 border border-emerald-200"}`}>
          {feedback.isErr ? <XCircle className="w-4 h-4 shrink-0" /> : <CheckCircle2 className="w-4 h-4 shrink-0" />}
          <span>{feedback.text}</span>
        </div>
      )}

      <form onSubmit={handleSave} className="space-y-4">
        <SemanticMemoryConfigFields
          sourceMode={sourceMode}
          providers={providers}
          providerId={providerId}
          embeddingModel={embeddingModel}
          customBaseUrl={customBaseUrl}
          customApiKey={customApiKey}
          customApiKeyMasked={status?.custom_api_key_masked ?? ""}
          autoRecallEnabled={autoRecallEnabled}
          autoRecallTopK={autoRecallTopK}
          autoRecallMinScore={autoRecallMinScore}
          onChangeSourceMode={setSourceMode}
          onChangeProviderId={setProviderId}
          onChangeEmbeddingModel={setEmbeddingModel}
          onChangeCustomBaseUrl={setCustomBaseUrl}
          onChangeCustomApiKey={setCustomApiKey}
          onChangeAutoRecallEnabled={setAutoRecallEnabled}
          onChangeAutoRecallTopK={setAutoRecallTopK}
          onChangeAutoRecallMinScore={setAutoRecallMinScore}
        />
        <SemanticMemoryActionsBar
          indexedMessages={status?.indexed_messages ?? 0}
          indexedDiaries={status?.indexed_diaries ?? 0}
          lastIndexedAt={status?.last_indexed_at ?? null}
          saving={saving}
          testing={testing}
          reindexing={reindexing}
          clearing={clearing}
          onTest={handleTest}
          onReindex={handleReindex}
          onClear={handleClear}
        />
      </form>
    </div>
  );
};
