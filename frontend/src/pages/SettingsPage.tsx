import React, { useState, useEffect, useCallback } from "react";
import { modelRolesApi, type ModelRolesResponse } from "@/api/modelRoles";
import {
  settingsApi,
  type ConnectionTestResponse,
  type LLMProviderResponse,
} from "@/api/settings";
import { CubicSimulatorCard } from "@/components/virtual-cubic/CubicSimulatorCard";
import { LlmProviderPanel } from "@/components/settings/LlmProviderPanel";
import { ModelRoleAssignmentCard } from "@/components/settings/ModelRoleAssignmentCard";
import { DecisionGatePanel } from "@/components/settings/DecisionGatePanel";
import { SemanticMemoryPanel } from "@/components/settings/SemanticMemoryPanel";
import { SettingsAppearanceBar } from "@/components/settings/SettingsAppearanceBar";
import { FeatureModulesPanel } from "@/components/settings/FeatureModulesPanel";
import { ProactiveCompanionPanel } from "@/components/settings/ProactiveCompanionPanel";
import { BreakPresencePanel } from "@/components/settings/BreakPresencePanel";
import { DiscordChannelPanel } from "@/components/settings/DiscordChannelPanel";
import { GoogleSyncPanel } from "@/components/settings/GoogleSyncPanel";
import { useAppStore } from "@/stores/useAppStore";
import {
  Settings,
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
  const { syncFeatureToggles } = useAppStore();
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saveMsg, setSaveMsg] = useState<{ text: string; isErr: boolean } | null>(null);

  const [userName, setUserName] = useState("");
  const [botName, setBotName] = useState("");
  const [timezone, setTimezone] = useState("Asia/Taipei");
  const [currency, setCurrency] = useState("TWD");
  const [fireflyUrl, setFireflyUrl] = useState("");
  const [fireflyToken, setFireflyToken] = useState("");

  const [fireflyTest, setFireflyTest] = useState<ConnectionTestResponse | null>(null);
  const [testingFf, setTestingFf] = useState(false);
  const [providers, setProviders] = useState<LLMProviderResponse[]>([]);
  const [modelRoles, setModelRoles] = useState<ModelRolesResponse | null>(null);
  const [hubRefreshKey, setHubRefreshKey] = useState(0);

  const loadModelHub = useCallback(async () => {
    const [provList, rolesRes] = await Promise.all([
      settingsApi.listProviders().catch(() => []),
      modelRolesApi.getRoles().catch(() => null),
    ]);
    setProviders(provList);
    setModelRoles(rolesRes);
  }, []);

  const loadSettings = useCallback(async () => {
    try {
      const res = await settingsApi.getSettings();
      syncFeatureToggles(res);
      setUserName(res.user_name);
      setBotName(res.bot_name);
      setTimezone(res.timezone);
      setCurrency(res.currency);
      setFireflyUrl(res.firefly_base_url);
      setFireflyToken(res.firefly_api_token);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }, [syncFeatureToggles]);

  const handleModelHubChanged = useCallback(async () => {
    await Promise.all([loadModelHub(), loadSettings()]);
    setHubRefreshKey((k) => k + 1);
  }, [loadModelHub, loadSettings]);

  useEffect(() => {
    void Promise.all([loadSettings(), loadModelHub()]);
  }, [loadSettings, loadModelHub]);

  const handleSaveGeneral = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSaveMsg(null);
    try {
      const res = await settingsApi.updateSettings({
        user_name: userName,
        bot_name: botName,
        timezone,
        currency,
        firefly_base_url: fireflyUrl,
        firefly_api_token: fireflyToken,
      });
      setFireflyToken(res.firefly_api_token);
      setSaveMsg({ text: "一般設定與 Firefly 連線設定已成功儲存！", isErr: false });
    } catch (err) {
      setSaveMsg({
        text: `儲存失敗: ${err instanceof Error ? err.message : String(err)}`,
        isErr: true,
      });
    } finally {
      setSaving(false);
    }
  };

  const runFireflyProbe = async () => {
    setTestingFf(true);
    setFireflyTest(
      await settingsApi
        .testFirefly()
        .catch((e) => ({ ok: false, provider: "firefly", message: String(e) }))
    );
    setTestingFf(false);
  };

  if (loading) return <div className="p-8 text-center text-xs text-slate-400">載入設定中...</div>;

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <SettingsAppearanceBar />

      <div className="wasat-card p-4 rounded-2xl">
        <h1 className="text-xl font-extrabold flex items-center gap-2">
          <Settings className="w-5 h-5 text-[#D97757] dark:text-[#E88D6D]" />
          系統環境與供應商設定
        </h1>
        <p className="text-xs text-[var(--wasat-text-muted)]">
          管理命名 LLM 供應商、/v1/models 探測、LiteLLM YAML 匯入、時區及 Firefly III
        </p>
      </div>

      {/* Feature Modules, Unified AI Provider Pool & Five-Role Model Routing Hub */}
      <FeatureModulesPanel onUpdated={loadSettings} />
      <LlmProviderPanel providers={providers} onProvidersChanged={handleModelHubChanged} />
      <ModelRoleAssignmentCard providers={providers} roles={modelRoles} onSaved={handleModelHubChanged} />
      <DecisionGatePanel refreshKey={hubRefreshKey} />
      <SemanticMemoryPanel embeddingRole={modelRoles?.embedding ?? null} refreshKey={hubRefreshKey} />
      <ProactiveCompanionPanel workerRole={modelRoles?.worker ?? null} />
      <BreakPresencePanel />
      <DiscordChannelPanel />
      <GoogleSyncPanel />

      {saveMsg && (
        <div
          className={`p-3 rounded-xl text-xs font-semibold flex items-center gap-2 ${
            saveMsg.isErr
              ? "bg-rose-50 text-rose-600 border border-rose-200"
              : "bg-emerald-50 text-emerald-600 border border-emerald-200"
          }`}
        >
          {saveMsg.isErr ? <XCircle className="w-4 h-4" /> : <CheckCircle className="w-4 h-4" />}
          <span>{saveMsg.text}</span>
        </div>
      )}

      <form onSubmit={handleSaveGeneral} className="space-y-6">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm space-y-3">
            <h2 className="text-sm font-bold flex items-center gap-2">
              <Globe className="w-4 h-4 text-sky-500" /> 個人稱呼與時區
            </h2>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-[11px] font-semibold text-slate-500 mb-1">使用者稱呼</label>
                <input
                  type="text"
                  value={userName}
                  onChange={(e) => setUserName(e.target.value)}
                  className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-500 mb-1">助理稱呼</label>
                <input
                  type="text"
                  value={botName}
                  onChange={(e) => setBotName(e.target.value)}
                  className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-[11px] font-semibold text-slate-500 mb-1">時區 (IANA)</label>
                <select
                  value={timezone}
                  onChange={(e) => setTimezone(e.target.value)}
                  className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono"
                >
                  {TIMEZONES.map((tz) => (
                    <option key={tz.value} value={tz.value}>
                      {tz.label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-500 mb-1">預設貨幣</label>
                <select
                  value={currency}
                  onChange={(e) => setCurrency(e.target.value)}
                  className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono"
                >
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
              <button
                type="button"
                onClick={runFireflyProbe}
                disabled={testingFf}
                className="px-2.5 py-1 text-[11px] font-bold rounded-lg border border-slate-300 dark:border-slate-700 flex items-center gap-1"
              >
                <RotateCw className={`w-3 h-3 ${testingFf ? "animate-spin" : ""}`} /> 連線測試
              </button>
            </div>
            {fireflyTest && (
              <div
                className={`p-2 rounded-xl text-[11px] font-mono ${
                  fireflyTest.ok ? "bg-emerald-50 text-emerald-600" : "bg-rose-50 text-rose-600"
                }`}
              >
                {fireflyTest.message}
              </div>
            )}
            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">Base URL</label>
              <input
                type="text"
                value={fireflyUrl}
                onChange={(e) => setFireflyUrl(e.target.value)}
                className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">PAT 金鑰</label>
              <input
                type="text"
                value={fireflyToken}
                onChange={(e) => setFireflyToken(e.target.value)}
                className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
              />
            </div>
          </div>
        </div>

        <button
          type="submit"
          disabled={saving}
          className="w-full py-2.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold text-xs flex items-center justify-center gap-2 shadow-md disabled:opacity-50 transition-colors"
        >
          <Save className="w-4 h-4" />
          <span>{saving ? "儲存中..." : "儲存個人與 Firefly 設定"}</span>
        </button>
      </form>

      <div id="cubic-simulator">
        <CubicSimulatorCard />
      </div>
    </div>
  );
};
