import React, { useCallback, useEffect, useState } from "react";
import { agentApi, type PersonaResponse } from "@/api/agent";
import { discordApi, type DiscordStatusResponse } from "@/api/discord";
import { googleApi, type GoogleStatusResponse } from "@/api/google";
import { modelRolesApi, type ModelRoleName, type ModelRolesResponse } from "@/api/modelRoles";
import { webRadarApi, type WebRadarConfigResponse, type WebSearchProvider } from "@/api/webRadar";
import {
  settingsApi,
  type AppSettingsResponse,
  type ConnectionTestResponse,
  type LLMProviderResponse,
} from "@/api/settings";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { AvatarPreviewPanel } from "@/components/settings/AvatarPreviewPanel";
import { DiscordChannelPanel } from "@/components/settings/DiscordChannelPanel";
import { FireflySettingsPanel } from "@/components/settings/FireflySettingsPanel";
import { GoogleSyncPanel } from "@/components/settings/GoogleSyncPanel";
import { LlmProviderPanel } from "@/components/settings/LlmProviderPanel";
import { ModelRoleAssignmentCard } from "@/components/settings/ModelRoleAssignmentCard";
import { PersonalProfileBar } from "@/components/settings/PersonalProfileBar";
import { SettingsAccordionItem } from "@/components/settings/SettingsAccordionItem";
import { SettingsAppearanceBar } from "@/components/settings/SettingsAppearanceBar";
import { WebRadarPanel } from "@/components/settings/WebRadarPanel";
import { CubicSimulatorCard } from "@/components/virtual-cubic/CubicSimulatorCard";
import { useAppStore } from "@/stores/useAppStore";
import { useAvatarStore } from "@/stores/useAvatarStore";
import { Bot, CalendarCheck, Flame, Globe, KeyRound, MessageSquare, Palette, Save, Settings, Sparkles } from "lucide-react";

const PERSONAL_FORM_ID = "wasat-personal-profile-form";
const WEB_PROVIDER_LABELS: Record<WebSearchProvider, string> = {
  rss_only: "免費新聞",
  tavily: "Tavily",
  brave: "Brave",
  searxng: "SearXNG",
};

interface SettingsPageProps {
  defaultExpandedRole?: ModelRoleName | null;
}

export const SettingsPage: React.FC<SettingsPageProps> = ({ defaultExpandedRole = null }) => {
  const { syncFeatureToggles } = useAppStore();
  const activePack = useAvatarStore((s) => s.activePack);

  const [loading, setLoading] = useState(true);
  const [appSettings, setAppSettings] = useState<AppSettingsResponse | null>(null);
  const [activePersona, setActivePersona] = useState<PersonaResponse | null>(null);
  const [fireflyProbe, setFireflyProbe] = useState<ConnectionTestResponse | null>(null);
  const [providers, setProviders] = useState<LLMProviderResponse[]>([]);
  const [modelRoles, setModelRoles] = useState<ModelRolesResponse | null>(null);
  const [discordStatus, setDiscordStatus] = useState<DiscordStatusResponse | null>(null);
  const [googleStatus, setGoogleStatus] = useState<GoogleStatusResponse | null>(null);
  const [webRadarConfig, setWebRadarConfig] = useState<WebRadarConfigResponse | null>(null);
  const [personalSaving, setPersonalSaving] = useState(false);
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
      setAppSettings(res);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }, [syncFeatureToggles]);

  const loadExternalSummaries = useCallback(async () => {
    const [dc, gg, wr, personas] = await Promise.all([
      discordApi.getStatus().catch(() => null),
      googleApi.getStatus().catch(() => null),
      webRadarApi.getConfig().catch(() => null),
      agentApi.getPersonas().catch(() => []),
    ]);
    if (dc) setDiscordStatus(dc);
    if (gg) setGoogleStatus(gg);
    if (wr) setWebRadarConfig(wr);
    const found = personas.find((p) => p.is_active) ?? personas[0] ?? null;
    if (found) setActivePersona(found);
  }, []);

  const handleModelHubChanged = useCallback(async () => {
    await Promise.all([loadModelHub(), loadSettings()]);
    setHubRefreshKey((k) => k + 1);
  }, [loadModelHub, loadSettings]);

  useEffect(() => {
    void Promise.all([loadSettings(), loadModelHub(), loadExternalSummaries()]);
  }, [loadSettings, loadModelHub, loadExternalSummaries]);

  if (loading || !appSettings) {
    return <div className="p-8 text-center text-xs text-slate-400">載入設定中...</div>;
  }

  const effectiveBotName =
    appSettings.bot_name.trim() || activePersona?.name.trim() || "W.A.S.A.T.";
  const personalBadge = `${effectiveBotName} · ${activePack ? activePack.name : "暖光徽章"}`;

  const activeProvider = providers.find((p) => p.is_active) ?? providers[0] ?? null;
  const providerBadge = activeProvider
    ? `${activeProvider.name} · ${activeProvider.cached_models.length || 1} 個模型`
    : "未設定";

  const fireflyBadge = fireflyProbe
    ? fireflyProbe.ok
      ? "已連線"
      : "連線異常"
    : appSettings.firefly_api_token.trim()
    ? "已設定"
    : "未設定";

  const discordBadge = discordStatus?.running
    ? "運行中"
    : discordStatus?.config.enabled
    ? "已啟用"
    : "未啟用";

  const googleBadge = googleStatus?.connected
    ? googleStatus.account_email || "已連結"
    : "未連結";
  const webRadarBadge = webRadarConfig?.enabled
    ? `已啟用 · ${WEB_PROVIDER_LABELS[webRadarConfig.provider]}`
    : "未啟用";

  const hasGoogleOAuthCallback = new URLSearchParams(window.location.search).has("google_auth");

  const handleSettingsUpdated = (updated: AppSettingsResponse) => {
    setAppSettings(updated);
    syncFeatureToggles(updated);
  };

  return (
    <div className="max-w-[1440px] mx-auto space-y-5">
      <header className="px-1">
        <h1 className="text-xl md:text-2xl font-bold flex items-center gap-2 tracking-tight text-[var(--wasat-text)]">
          <Settings className="w-5 h-5 text-[#D97757] dark:text-[#E88D6D]" />
          <span>系統設定</span>
        </h1>
      </header>

      {/* 大分類 1：外觀與外部設定 */}
      <WarmInteractiveCard glowTone="sage" padding="md" contentClassName="space-y-4">
        <div className="flex items-center gap-2">
          <Palette className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
          <h2 className="text-sm font-extrabold text-[var(--wasat-text)]">外觀與外部設定</h2>
        </div>

        <SettingsAppearanceBar embedded />

        <div className="space-y-2.5">
          <SettingsAccordionItem
            title="個人與夥伴設定"
            icon={<Sparkles className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />}
            badge={personalBadge}
            badgeTone={activePack ? "accent" : "muted"}
          >
            <div className="space-y-4">
              <PersonalProfileBar
                initial={appSettings}
                formId={PERSONAL_FORM_ID}
                hideSubmitButton
                onSavingChange={setPersonalSaving}
                onUpdated={handleSettingsUpdated}
              />
              <div className="border-t border-dashed border-[var(--wasat-border)] pt-4">
                <AvatarPreviewPanel
                  embedded
                  assistantName={effectiveBotName}
                  footerRightSlot={
                    <button
                      type="submit"
                      form={PERSONAL_FORM_ID}
                      disabled={personalSaving}
                      className="px-4 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold text-xs flex items-center gap-1.5 shadow-sm disabled:opacity-50 transition-colors shrink-0"
                    >
                      <Save className="w-3.5 h-3.5" />
                      <span>{personalSaving ? "儲存中..." : "儲存個人與夥伴設定"}</span>
                    </button>
                  }
                />
              </div>
            </div>
          </SettingsAccordionItem>

          <SettingsAccordionItem
            title="Firefly III 記帳連線"
            icon={<Flame className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />}
            badge={fireflyBadge}
            badgeTone={
              fireflyProbe
                ? fireflyProbe.ok
                  ? "success"
                  : "warning"
                : appSettings.firefly_api_token.trim()
                ? "success"
                : "muted"
            }
          >
            <FireflySettingsPanel
              initial={appSettings}
              onUpdated={handleSettingsUpdated}
              onProbeResult={setFireflyProbe}
            />
          </SettingsAccordionItem>

          <SettingsAccordionItem
            title="Discord 機器人"
            icon={<MessageSquare className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />}
            badge={discordBadge}
            badgeTone={
              discordStatus?.running
                ? "success"
                : discordStatus?.config.enabled
                ? "warning"
                : "muted"
            }
          >
            <DiscordChannelPanel embedded onStatusChange={setDiscordStatus} />
          </SettingsAccordionItem>

          <SettingsAccordionItem
            title="Google 日曆與待辦"
            icon={<CalendarCheck className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" />}
            badge={googleBadge}
            badgeTone={googleStatus?.connected ? "success" : "muted"}
            defaultOpen={hasGoogleOAuthCallback}
          >
            <GoogleSyncPanel embedded onStatusChange={setGoogleStatus} />
          </SettingsAccordionItem>

          <SettingsAccordionItem
            title="連網搜尋與新鮮事"
            icon={<Globe className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" />}
            badge={webRadarBadge}
            badgeTone={webRadarConfig?.enabled ? "success" : "muted"}
          >
            <WebRadarPanel onConfigChange={setWebRadarConfig} />
          </SettingsAccordionItem>
        </div>
      </WarmInteractiveCard>

      {/* 大分類 2：AI 供應商連線設定 */}
      <WarmInteractiveCard glowTone="terracotta" padding="md" contentClassName="space-y-4">
        <div className="flex items-center gap-2">
          <Bot className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
          <h2 className="text-sm font-extrabold text-[var(--wasat-text)]">AI 供應商連線設定</h2>
        </div>

        <SettingsAccordionItem
          title="供應商連線與 API 金鑰管理"
          icon={<KeyRound className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" />}
          badge={providerBadge}
          badgeTone={activeProvider ? "success" : "muted"}
        >
          <LlmProviderPanel embedded providers={providers} onProvidersChanged={handleModelHubChanged} />
        </SettingsAccordionItem>

        <ModelRoleAssignmentCard
          embedded
          providers={providers}
          roles={modelRoles}
          activePersona={activePersona}
          defaultExpandedRole={defaultExpandedRole}
          refreshKey={hubRefreshKey}
          onSaved={handleModelHubChanged}
          onFeatureTogglesUpdated={() => void loadSettings()}
        />
      </WarmInteractiveCard>

      <div id="cubic-simulator">
        <CubicSimulatorCard />
      </div>
    </div>
  );
};
