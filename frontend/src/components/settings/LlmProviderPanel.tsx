import React, { useEffect, useState } from "react";
import {
  settingsApi,
  type ConnectionTestResponse,
  type LLMProviderResponse,
} from "@/api/settings";
import { LiteLLMYamlImporter } from "./LiteLLMYamlImporter";
import {
  CheckCircle,
  Cpu,
  Download,
  FileCode2,
  Plus,
  RotateCw,
  Save,
  Trash2,
  XCircle,
} from "lucide-react";

interface Props {
  providers: LLMProviderResponse[];
  onProvidersChanged: () => Promise<void>;
}

const PRESETS = {
  ollama: { name: "Local Ollama", baseUrl: "http://localhost:11434/v1", model: "llama3.1:8b" },
  litellm_proxy: { name: "Local LiteLLM Proxy", baseUrl: "http://127.0.0.1:8989/v1", model: "gemini-2.5-flash" },
  openai: { name: "OpenAI Official", baseUrl: "https://api.openai.com/v1", model: "gpt-4o-mini" },
} as const;

export const LlmProviderPanel: React.FC<Props> = ({ providers, onProvidersChanged }) => {
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [name, setName] = useState("Local Ollama");
  const [mode, setMode] = useState<"openai_compatible" | "litellm">("openai_compatible");
  const [baseUrl, setBaseUrl] = useState("http://localhost:11434/v1");
  const [apiKey, setApiKey] = useState("");
  const [model, setModel] = useState("llama3.1:8b");
  const [discoveredModels, setDiscoveredModels] = useState<string[]>([]);

  const [testing, setTesting] = useState(false);
  const [fetchingModels, setFetchingModels] = useState(false);
  const [savingProv, setSavingProv] = useState(false);
  const [showYamlImport, setShowYamlImport] = useState(false);
  const [probeRes, setProbeRes] = useState<ConnectionTestResponse | null>(null);

  const selectProvider = (p: LLMProviderResponse) => {
    setSelectedId(p.id);
    setName(p.name);
    setMode(p.provider_mode);
    setBaseUrl(p.base_url);
    setApiKey(p.api_key_masked);
    setModel(p.default_model);
    setDiscoveredModels(p.cached_models || []);
    setProbeRes(null);
  };

  useEffect(() => {
    if (providers.length === 0) return;
    if (selectedId === null) {
      selectProvider(providers.find((p) => p.is_active) ?? providers[0]);
      return;
    }
    const updated = providers.find((p) => p.id === selectedId);
    if (updated) setDiscoveredModels(updated.cached_models || []);
  }, [providers, selectedId]);

  const applyPreset = (key: keyof typeof PRESETS) => {
    const p = PRESETS[key];
    setSelectedId(null);
    setProbeRes(null);
    setName(p.name);
    setMode("openai_compatible");
    setBaseUrl(p.baseUrl);
    setApiKey("");
    setModel(p.model);
    setDiscoveredModels([]);
  };

  const handleFetchModels = async () => {
    setFetchingModels(true);
    setProbeRes(null);
    try {
      const res = await settingsApi.fetchModels({
        provider_id: selectedId ?? undefined,
        base_url: baseUrl,
        api_key: apiKey,
      });
      if (res.ok && res.models.length > 0) {
        setDiscoveredModels(res.models);
        if (!res.models.includes(model)) setModel(res.models[0]);
        if (selectedId !== null) await onProvidersChanged();
      }
      setProbeRes({ ok: res.ok, provider: mode, message: res.message });
    } catch (err) {
      setProbeRes({ ok: false, provider: mode, message: String(err) });
    } finally {
      setFetchingModels(false);
    }
  };

  const handleInlineTest = async () => {
    setTesting(true);
    setProbeRes(null);
    try {
      setProbeRes(
        await settingsApi.testLLM({
          provider_id: selectedId ?? undefined,
          provider_mode: mode,
          base_url: baseUrl,
          api_key: apiKey,
          model,
        })
      );
    } catch (err) {
      setProbeRes({ ok: false, provider: mode, message: String(err) });
    } finally {
      setTesting(false);
    }
  };

  const handleSaveProvider = async () => {
    setSavingProv(true);
    setProbeRes(null);
    try {
      const existing = selectedId !== null ? providers.find((p) => p.id === selectedId) : undefined;
      const shouldActivate = existing ? existing.is_active : providers.length === 0;
      const payload = {
        name,
        provider_mode: mode,
        base_url: baseUrl,
        api_key: apiKey,
        default_model: model,
        cached_models: discoveredModels,
        is_active: shouldActivate,
      };
      const saved =
        selectedId !== null
          ? await settingsApi.updateProvider(selectedId, payload)
          : await settingsApi.createProvider(payload);
      selectProvider(saved);
      await onProvidersChanged();
      setProbeRes({ ok: true, provider: mode, message: `已儲存供應商「${saved.name}」並同步模型清單！` });
    } catch (err) {
      setProbeRes({ ok: false, provider: mode, message: String(err) });
    } finally {
      setSavingProv(false);
    }
  };

  return (
    <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-extrabold flex items-center gap-2">
            <Cpu className="w-4 h-4 text-emerald-500" /> AI 供應商連線池 & /v1/models 探測
          </h2>
          <p className="text-[11px] text-slate-500 mt-0.5">
            一般用戶只需填 1 組供應商即可於下方分配全部角色；若要跨廠商混搭（如 DeepSeek 聊天 ＋ Ollama Embedding）可在此新增第 2 組。本機端點免填 API Key。
          </p>
        </div>
        <div className="flex items-center gap-1.5">
          <button type="button" onClick={() => applyPreset("ollama")} className="px-2.5 py-1 text-[11px] font-bold rounded-lg bg-slate-100 dark:bg-slate-800">
            + 本機 Ollama
          </button>
          <button type="button" onClick={() => applyPreset("litellm_proxy")} className="px-2.5 py-1 text-[11px] font-bold rounded-lg bg-slate-100 dark:bg-slate-800">
            + LiteLLM Proxy
          </button>
          <button type="button" onClick={() => setShowYamlImport((v) => !v)} className="px-2.5 py-1 text-[11px] font-bold rounded-lg border border-indigo-300 dark:border-indigo-700 text-indigo-600 dark:text-indigo-400 flex items-center gap-1">
            <FileCode2 className="w-3.5 h-3.5" /> 匯入 config.yaml
          </button>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 pt-1">
        {providers.map((p) => (
          <div
            key={p.id}
            onClick={() => selectProvider(p)}
            className={`cursor-pointer px-3 py-1.5 rounded-xl text-xs font-semibold border flex items-center gap-2 ${
              selectedId === p.id
                ? "bg-indigo-50 dark:bg-indigo-950/80 border-indigo-400 text-indigo-700 dark:text-indigo-300"
                : "bg-slate-50 dark:bg-slate-800/60 border-slate-200 dark:border-slate-700"
            }`}
          >
            <span className={`w-2 h-2 rounded-full ${p.is_active ? "bg-emerald-500" : "bg-slate-400"}`} />
            <span>{p.name}</span>
            <span className="text-[10px] font-mono opacity-75">({p.cached_models.length || 1} 模型)</span>
            {!p.is_active && (
              <button
                type="button"
                onClick={async (e) => {
                  e.stopPropagation();
                  selectProvider(await settingsApi.activateProvider(p.id));
                  await onProvidersChanged();
                }}
                className="text-[10px] px-1.5 py-0.5 rounded bg-emerald-600 text-white font-bold"
              >
                設為主供應商
              </button>
            )}
            {providers.length > 1 && (
              <button
                type="button"
                onClick={async (e) => {
                  e.stopPropagation();
                  await settingsApi.deleteProvider(p.id);
                  setSelectedId(null);
                  await onProvidersChanged();
                }}
                className="text-slate-400 hover:text-rose-500"
              >
                <Trash2 className="w-3 h-3" />
              </button>
            )}
          </div>
        ))}
        <button type="button" onClick={() => applyPreset("openai")} className="px-2.5 py-1.5 rounded-xl text-xs font-bold border border-dashed border-slate-300 dark:border-slate-700 text-slate-500 flex items-center gap-1">
          <Plus className="w-3.5 h-3.5" /> 新增供應商
        </button>
      </div>

      {showYamlImport && (
        <LiteLLMYamlImporter
          onImported={async (imported) => {
            selectProvider(imported);
            setShowYamlImport(false);
            await onProvidersChanged();
            setProbeRes({ ok: true, provider: "openai_compatible", message: `成功匯入 ${imported.cached_models.length} 個模型並啟用「${imported.name}」！` });
          }}
          onError={(msg) => setProbeRes({ ok: false, provider: "litellm", message: msg })}
        />
      )}

      {probeRes && (
        <div className={`p-2.5 rounded-xl text-xs font-mono flex items-center gap-1.5 ${probeRes.ok ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-600"}`}>
          {probeRes.ok ? <CheckCircle className="w-4 h-4 shrink-0" /> : <XCircle className="w-4 h-4 shrink-0" />}
          <span>{probeRes.message}</span>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">供應商名稱</label>
          <input type="text" value={name} onChange={(e) => setName(e.target.value)} className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">驅動模式</label>
          <select value={mode} onChange={(e) => setMode(e.target.value as "openai_compatible" | "litellm")} className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono">
            <option value="openai_compatible">OpenAI-Compatible (推薦/Proxy)</option>
            <option value="litellm">LiteLLM Python SDK</option>
          </select>
        </div>
        <div className="sm:col-span-2">
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">Base URL (本機 localhost / 127.0.0.1 免填 API Key)</label>
          <input type="text" value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">API Key (本機可留空)</label>
          <input type="text" value={apiKey} onChange={(e) => setApiKey(e.target.value)} placeholder="本機可留空，遠端填 sk-..." className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">預設模型（已探測 {discoveredModels.length} 個，完整列出無截斷）</label>
          <div className="flex gap-2">
            {discoveredModels.length > 0 && (
              <select
                value={discoveredModels.includes(model) ? model : ""}
                onChange={(e) => e.target.value && setModel(e.target.value)}
                className="w-1/2 px-2.5 py-1.5 text-xs font-mono rounded-xl border border-indigo-300 dark:border-indigo-700 bg-indigo-50/40 dark:bg-slate-800"
              >
                <option value="" disabled>全部模型 ({discoveredModels.length})</option>
                {discoveredModels.map((m) => (
                  <option key={m} value={m}>{m}</option>
                ))}
              </select>
            )}
            <input type="text" value={model} onChange={(e) => setModel(e.target.value)} className="flex-1 px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-end gap-2 pt-1">
        <button type="button" onClick={handleFetchModels} disabled={fetchingModels} className="px-3 py-1.5 rounded-xl border border-slate-300 dark:border-slate-700 text-xs font-bold flex items-center gap-1.5">
          <Download className={`w-3.5 h-3.5 ${fetchingModels ? "animate-bounce" : ""}`} /> 拉取 /v1/models 清單
        </button>
        <button type="button" onClick={handleInlineTest} disabled={testing} className="px-3 py-1.5 rounded-xl border border-slate-300 dark:border-slate-700 text-xs font-bold flex items-center gap-1.5">
          <RotateCw className={`w-3.5 h-3.5 ${testing ? "animate-spin" : ""}`} /> 直接測試連線
        </button>
        <button type="button" onClick={handleSaveProvider} disabled={savingProv} className="px-4 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold flex items-center gap-1.5">
          <Save className="w-3.5 h-3.5" /> {savingProv ? "儲存中..." : "儲存供應商"}
        </button>
      </div>
    </div>
  );
};
