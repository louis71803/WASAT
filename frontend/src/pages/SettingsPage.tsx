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
import { AvatarPreviewPanel } from "@/components/settings/AvatarPreviewPanel";
import { FeatureModulesPanel } from "@/components/settings/FeatureModulesPanel";
import { ProactiveCompanionPanel } from "@/components/settings/ProactiveCompanionPanel";
import { BreakPresencePanel } from "@/components/settings/BreakPresencePanel";
import { DiscordChannelPanel } from "@/components/settings/DiscordChannelPanel";
import { GoogleSyncPanel } from "@/components/settings/GoogleSyncPanel";
import { GeneralFireflySettingsForm } from "@/components/settings/GeneralFireflySettingsForm";
import { useAppStore } from "@/stores/useAppStore";
import { Settings, CheckCircle, XCircle } from "lucide-react";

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
    <div className="max-w-[1440px] mx-auto space-y-5">
      <header className="px-1">
        <h1 className="text-xl md:text-2xl font-bold flex items-center gap-2 tracking-tight text-[var(--wasat-text)]">
          <Settings className="w-5 h-5 text-[#D97757] dark:text-[#E88D6D]" />
          系統環境與供應商設定
        </h1>
        <p className="text-xs text-[var(--wasat-text-muted)] mt-0.5">
          管理命名 LLM 供應商、/v1/models 探測、LiteLLM YAML 匯入、時區及 Firefly III
        </p>
      </header>

      <SettingsAppearanceBar />
      <AvatarPreviewPanel />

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

      <GeneralFireflySettingsForm
        userName={userName}
        botName={botName}
        timezone={timezone}
        currency={currency}
        fireflyUrl={fireflyUrl}
        fireflyToken={fireflyToken}
        fireflyTest={fireflyTest}
        testingFf={testingFf}
        saving={saving}
        onChangeUserName={setUserName}
        onChangeBotName={setBotName}
        onChangeTimezone={setTimezone}
        onChangeCurrency={setCurrency}
        onChangeFireflyUrl={setFireflyUrl}
        onChangeFireflyToken={setFireflyToken}
        onTestFirefly={runFireflyProbe}
        onSubmit={handleSaveGeneral}
      />

      <div id="cubic-simulator">
        <CubicSimulatorCard />
      </div>
    </div>
  );
};
