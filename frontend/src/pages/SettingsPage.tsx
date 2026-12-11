import React, { useState, useEffect } from "react";
import { settingsApi, type ConnectionTestResponse } from "@/api/settings";
import { CubicSimulatorCard } from "@/components/virtual-cubic/CubicSimulatorCard";
import {
  Settings,
  Cpu,
  Flame,
  Globe,
  CheckCircle,
  XCircle,
  Save,
  RotateCw,
} from "lucide-react";

const TIMEZONES = [
  { value: "Asia/Taipei", label: "Asia/Taipei (UTC+8)" },
  { value: "Asia/Tokyo", label: "Asia/Tokyo (UTC+9)" },
  { value: "Europe/Dublin", label: "Europe/Dublin (UTC+0)" },
  { value: "Europe/London", label: "Europe/London (UTC+0)" },
  { value: "Europe/Berlin", label: "Europe/Berlin (UTC+1)" },
  { value: "America/New_York", label: "America/New_York (UTC-5)" },
  { value: "UTC", label: "UTC (UTC+0)" },
];

export const SettingsPage: React.FC = () => {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saveMsg, setSaveMsg] = useState<{ text: string; isErr: boolean } | null>(null);

  const [userName, setUserName] = useState("");
  const [botName, setBotName] = useState("");
  const [timezone, setTimezone] = useState("Asia/Taipei");
  const [currency, setCurrency] = useState("TWD");
  const [llmMode, setLlmMode] = useState<"openai_compatible" | "litellm">("openai_compatible");
  const [llmBaseUrl, setLlmBaseUrl] = useState("");
  const [llmApiKey, setLlmApiKey] = useState("");
  const [llmModel, setLlmModel] = useState("");
  const [fireflyUrl, setFireflyUrl] = useState("");
  const [fireflyToken, setFireflyToken] = useState("");

  const [fireflyTest, setFireflyTest] = useState<ConnectionTestResponse | null>(null);
  const [llmTest, setLlmTest] = useState<ConnectionTestResponse | null>(null);
  const [testingFf, setTestingFf] = useState(false);
  const [testingLlm, setTestingLlm] = useState(false);

  useEffect(() => {
    settingsApi
      .getSettings()
      .then((res) => {
        setUserName(res.user_name);
        setBotName(res.bot_name);
        setTimezone(res.timezone);
        setCurrency(res.currency);
        setLlmMode(res.llm_provider_mode);
        setLlmBaseUrl(res.llm_base_url);
        setLlmApiKey(res.llm_api_key);
        setLlmModel(res.llm_model);
        setFireflyUrl(res.firefly_base_url);
        setFireflyToken(res.firefly_api_token);
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSaveMsg(null);
    try {
      const res = await settingsApi.updateSettings({
        user_name: userName,
        bot_name: botName,
        timezone,
        currency,
        llm_provider_mode: llmMode,
        llm_base_url: llmBaseUrl,
        llm_api_key: llmApiKey,
        llm_model: llmModel,
        firefly_base_url: fireflyUrl,
        firefly_api_token: fireflyToken,
      });
      setLlmApiKey(res.llm_api_key);
      setFireflyToken(res.firefly_api_token);
      setSaveMsg({ text: "系統設定已成功儲存並加密持久化！", isErr: false });
    } catch (err) {
      setSaveMsg({
        text: `儲存失敗: ${err instanceof Error ? err.message : String(err)}`,
        isErr: true,
      });
    } finally {
      setSaving(false);
    }
  };

  const runProbe = async (kind: "ff" | "llm") => {
    if (kind === "ff") {
      setTestingFf(true);
      setFireflyTest(await settingsApi.testFirefly().catch((e) => ({ ok: false, provider: "firefly", message: String(e) })));
      setTestingFf(false);
    } else {
      setTestingLlm(true);
      setLlmTest(await settingsApi.testLLM().catch((e) => ({ ok: false, provider: llmMode, message: String(e) })));
      setTestingLlm(false);
    }
  };

  if (loading) return <div className="p-8 text-center text-xs text-slate-400">載入設定中...</div>;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 space-y-6">
      <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm">
        <h1 className="text-xl font-extrabold flex items-center gap-2">
          <Settings className="w-5 h-5 text-indigo-500" />
          系統環境與供應商設定
        </h1>
        <p className="text-xs text-slate-500">管理雙軌 LLM、跨時區設定、Firefly III 連線及 HoloCubic 終端模擬</p>
      </div>

      {saveMsg && (
        <div
          className={`p-3 rounded-xl text-xs font-semibold flex items-center gap-2 ${
            saveMsg.isErr ? "bg-rose-50 text-rose-600 border border-rose-200" : "bg-emerald-50 text-emerald-600 border border-emerald-200"
          }`}
        >
          {saveMsg.isErr ? <XCircle className="w-4 h-4" /> : <CheckCircle className="w-4 h-4" />}
          <span>{saveMsg.text}</span>
        </div>
      )}

      <form onSubmit={handleSaveSettings} className="space-y-6">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm space-y-3">
            <h2 className="text-sm font-bold flex items-center gap-2">
              <Globe className="w-4 h-4 text-sky-500" /> 個人稱呼與時區
            </h2>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-[11px] font-semibold text-slate-500 mb-1">使用者稱呼</label>
                <input type="text" value={userName} onChange={(e) => setUserName(e.target.value)} className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-500 mb-1">助理稱呼</label>
                <input type="text" value={botName} onChange={(e) => setBotName(e.target.value)} className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-[11px] font-semibold text-slate-500 mb-1">時區 (IANA)</label>
                <select value={timezone} onChange={(e) => setTimezone(e.target.value)} className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono">
                  {TIMEZONES.map((tz) => (
                    <option key={tz.value} value={tz.value}>{tz.label}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-500 mb-1">預設貨幣</label>
                <select value={currency} onChange={(e) => setCurrency(e.target.value)} className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono">
                  <option value="TWD">TWD (新台幣)</option>
                  <option value="EUR">EUR (歐元)</option>
                  <option value="USD">USD (美元)</option>
                </select>
              </div>
            </div>
          </div>

          <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold flex items-center gap-2">
                <Flame className="w-4 h-4 text-rose-500" /> Firefly III 服務設定
              </h2>
              <button type="button" onClick={() => runProbe("ff")} disabled={testingFf} className="px-2.5 py-1 text-[11px] font-bold rounded-lg border border-slate-300 dark:border-slate-700 flex items-center gap-1">
                <RotateCw className={`w-3 h-3 ${testingFf ? "animate-spin" : ""}`} /> 連線測試
              </button>
            </div>
            {fireflyTest && (
              <div className={`p-2 rounded-xl text-[11px] font-mono ${fireflyTest.ok ? "bg-emerald-50 text-emerald-600" : "bg-rose-50 text-rose-600"}`}>
                {fireflyTest.message}
              </div>
            )}
            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">Base URL</label>
              <input type="text" value={fireflyUrl} onChange={(e) => setFireflyUrl(e.target.value)} className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">PAT 金鑰</label>
              <input type="text" value={fireflyToken} onChange={(e) => setFireflyToken(e.target.value)} className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
            </div>
          </div>
        </div>

        <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold flex items-center gap-2">
              <Cpu className="w-4 h-4 text-emerald-500" /> 雙軌 LLM 核心設定
            </h2>
            <button type="button" onClick={() => runProbe("llm")} disabled={testingLlm} className="px-2.5 py-1 text-[11px] font-bold rounded-lg border border-slate-300 dark:border-slate-700 flex items-center gap-1">
              <RotateCw className={`w-3 h-3 ${testingLlm ? "animate-spin" : ""}`} /> 探測模型
            </button>
          </div>
          {llmTest && (
            <div className={`p-2 rounded-xl text-[11px] font-mono ${llmTest.ok ? "bg-emerald-50 text-emerald-600" : "bg-rose-50 text-rose-600"}`}>
              {llmTest.message}
            </div>
          )}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">驅動模式</label>
              <select value={llmMode} onChange={(e) => setLlmMode(e.target.value as "openai_compatible" | "litellm")} className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono">
                <option value="openai_compatible">OpenAI-Compatible (預設)</option>
                <option value="litellm">LiteLLM (選配外掛)</option>
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">Base URL</label>
              <input type="text" value={llmBaseUrl} onChange={(e) => setLlmBaseUrl(e.target.value)} className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">Model</label>
              <input type="text" value={llmModel} onChange={(e) => setLlmModel(e.target.value)} className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
            </div>
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">API Key (加密存儲)</label>
            <input type="text" value={llmApiKey} onChange={(e) => setLlmApiKey(e.target.value)} className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
          </div>
        </div>

        <button type="submit" disabled={saving} className="w-full py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-xs flex items-center justify-center gap-2 shadow-md disabled:opacity-50">
          <Save className="w-4 h-4" />
          <span>{saving ? "儲存中..." : "儲存所有設定"}</span>
        </button>
      </form>

      <CubicSimulatorCard />
    </div>
  );
};
