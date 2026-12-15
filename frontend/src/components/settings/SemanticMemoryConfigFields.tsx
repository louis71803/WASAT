import React from "react";
import type { EmbeddingSourceMode } from "@/api/semanticMemory";
import type { LLMProviderResponse } from "@/api/settings";

interface Props {
  sourceMode: EmbeddingSourceMode;
  providers: LLMProviderResponse[];
  providerId: number | null;
  embeddingModel: string;
  customBaseUrl: string;
  customApiKey: string;
  customApiKeyMasked: string;
  autoRecallEnabled: boolean;
  autoRecallTopK: number;
  autoRecallMinScore: number;
  onChangeSourceMode: (mode: EmbeddingSourceMode) => void;
  onChangeProviderId: (id: number | null) => void;
  onChangeEmbeddingModel: (model: string) => void;
  onChangeCustomBaseUrl: (url: string) => void;
  onChangeCustomApiKey: (key: string) => void;
  onChangeAutoRecallEnabled: (enabled: boolean) => void;
  onChangeAutoRecallTopK: (topK: number) => void;
  onChangeAutoRecallMinScore: (score: number) => void;
}

export const SemanticMemoryConfigFields: React.FC<Props> = ({
  sourceMode,
  providers,
  providerId,
  embeddingModel,
  customBaseUrl,
  customApiKey,
  customApiKeyMasked,
  autoRecallEnabled,
  autoRecallTopK,
  autoRecallMinScore,
  onChangeSourceMode,
  onChangeProviderId,
  onChangeEmbeddingModel,
  onChangeCustomBaseUrl,
  onChangeCustomApiKey,
  onChangeAutoRecallEnabled,
  onChangeAutoRecallTopK,
  onChangeAutoRecallMinScore,
}) => {
  const selectedProvider =
    providers.find((p) => p.id === providerId) ??
    providers.find((p) => p.is_active) ??
    providers[0];
  const suggestedModels = selectedProvider?.cached_models ?? [];

  return (
    <div className="space-y-4 text-xs">
      {/* Source Mode Switcher */}
      <div className="space-y-2">
        <label className="block text-[11px] font-bold text-slate-500">Embedding 來源模式</label>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
          <button
            type="button"
            onClick={() => onChangeSourceMode("provider")}
            className={`p-2.5 rounded-xl border text-left transition-all ${
              sourceMode === "provider"
                ? "border-indigo-500 bg-indigo-50/70 dark:bg-indigo-950/40 text-indigo-700 dark:text-indigo-200 font-bold"
                : "border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/40 text-slate-600 dark:text-slate-400"
            }`}
          >
            <div>共用既有 LLM 供應商</div>
            <div className="text-[10px] font-normal opacity-80 mt-0.5">
              直接沿用已設定的供應商（如 LiteLLM Proxy）URL 與金鑰
            </div>
          </button>
          <button
            type="button"
            onClick={() => onChangeSourceMode("custom")}
            className={`p-2.5 rounded-xl border text-left transition-all ${
              sourceMode === "custom"
                ? "border-indigo-500 bg-indigo-50/70 dark:bg-indigo-950/40 text-indigo-700 dark:text-indigo-200 font-bold"
                : "border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/40 text-slate-600 dark:text-slate-400"
            }`}
          >
            <div>自訂外部 Embedding API</div>
            <div className="text-[10px] font-normal opacity-80 mt-0.5">
              獨立設定 OpenAI 相容端點（Ollama / OpenAI / Gemini 等）
            </div>
          </button>
        </div>
      </div>

      {/* Mode-specific fields */}
      {sourceMode === "provider" ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">
              命名供應商
            </label>
            <select
              value={selectedProvider?.id ?? ""}
              onChange={(e) => {
                const raw = e.target.value;
                onChangeProviderId(raw ? Number(raw) : null);
              }}
              className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            >
              {providers.length === 0 && <option value="">尚無已設定供應商</option>}
              {providers.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.base_url})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">
              Embedding 模型名稱
            </label>
            <input
              type="text"
              value={embeddingModel}
              onChange={(e) => onChangeEmbeddingModel(e.target.value)}
              placeholder="例如：wasat-embed 或 text-embedding-3-small"
              className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            />
            {suggestedModels.length > 0 && (
              <div className="flex flex-wrap gap-1 mt-1.5">
                {suggestedModels.slice(0, 8).map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => onChangeEmbeddingModel(m)}
                    className={`px-2 py-0.5 rounded-md text-[10px] font-mono border transition-colors ${
                      embeddingModel === m
                        ? "bg-indigo-600 text-white border-indigo-600"
                        : "bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-indigo-400"
                    }`}
                  >
                    {m}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">
              Base URL
            </label>
            <input
              type="text"
              value={customBaseUrl}
              onChange={(e) => onChangeCustomBaseUrl(e.target.value)}
              placeholder="http://localhost:11434/v1"
              className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            />
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">
              API Key（本機端點可留空）
            </label>
            <input
              type="password"
              autoComplete="new-password"
              value={customApiKey}
              onChange={(e) => onChangeCustomApiKey(e.target.value)}
              placeholder={
                customApiKeyMasked
                  ? `已安全儲存 (${customApiKeyMasked})，留空保留原值`
                  : "遠端端點請輸入 API Key"
              }
              className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            />
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">
              Model Name
            </label>
            <input
              type="text"
              value={embeddingModel}
              onChange={(e) => onChangeEmbeddingModel(e.target.value)}
              placeholder="nomic-embed-text / text-embedding-3-small"
              className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            />
          </div>
        </div>
      )}

      {/* Optional Auto Semantic Recall */}
      <div className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="font-bold text-slate-800 dark:text-slate-200">
              對話時自動語意召回（預設關閉）
            </div>
            <div className="text-[10px] text-slate-500">
              開啟後每次提問自動檢索 Top-K 相關歷史記憶注入 System Prompt（自動排除本對話近 40 筆）
            </div>
          </div>
          <label className="flex items-center gap-2 font-bold cursor-pointer">
            <input
              type="checkbox"
              checked={autoRecallEnabled}
              onChange={(e) => onChangeAutoRecallEnabled(e.target.checked)}
              className="w-4 h-4 rounded text-indigo-600 cursor-pointer"
            />
            <span>啟用自動召回</span>
          </label>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">
              召回筆數 Top-K（1 – 5，預設 3）
            </label>
            <input
              type="number"
              min={1}
              max={5}
              value={autoRecallTopK}
              onChange={(e) => {
                const n = Number(e.target.value);
                if (!Number.isNaN(n)) onChangeAutoRecallTopK(Math.max(1, Math.min(5, n)));
              }}
              className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
            />
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">
              相似度門檻（0.30 – 0.90，預設 0.55）
            </label>
            <input
              type="number"
              min={0.3}
              max={0.9}
              step={0.05}
              value={autoRecallMinScore}
              onChange={(e) => {
                const n = Number(e.target.value);
                if (!Number.isNaN(n)) onChangeAutoRecallMinScore(Math.max(0.3, Math.min(0.9, n)));
              }}
              className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
            />
          </div>
        </div>
      </div>
    </div>
  );
};
