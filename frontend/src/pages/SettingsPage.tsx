import React, { useCallback, useEffect, useState } from "react";
import { agentApi, type PersonaResponse } from "@/api/agent";
import { backupApi, type BackupStatusResponse } from "@/api/backup";
import { discordApi, type DiscordStatusResponse } from "@/api/discord";
import { googleApi, type GoogleStatusResponse } from "@/api/google";
import { modelRolesApi, type ModelRoleName, type ModelRolesResponse } from "@/api/modelRoles";
import { stickersApi, type StickerConfigResponse } from "@/api/stickers";
import { webRadarApi, type WebRadarConfigResponse } from "@/api/webRadar";
import {
  settingsApi,
  type AppSettingsResponse,
  type ConnectionTestResponse,
  type LLMProviderResponse,
} from "@/api/settings";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { ExternalIntegrationsSection } from "@/components/settings/ExternalIntegrationsSection";
import { GuideDocModal } from "@/components/settings/GuideDocModal";
import { LlmProviderPanel } from "@/components/settings/LlmProviderPanel";
import { ModelRoleAssignmentCard } from "@/components/settings/ModelRoleAssignmentCard";
import { SettingsAccordionItem } from "@/components/settings/SettingsAccordionItem";
import { SettingsAppearanceBar } from "@/components/settings/SettingsAppearanceBar";
import { CubicSimulatorCard } from "@/components/virtual-cubic/CubicSimulatorCard";
import { getActiveAutoExpandSection } from "@/components/onboarding/tourSteps";
import { useAppStore } from "@/stores/useAppStore";
import { useAvatarStore } from "@/stores/useAvatarStore";
import { useOnboardingStore } from "@/stores/useOnboardingStore";
import { BookOpen, Bot, KeyRound, Palette, Settings } from "lucide-react";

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
  const [stickerConfig, setStickerConfig] = useState<StickerConfigResponse | null>(null);
  const [backupStatus, setBackupStatus] = useState<BackupStatusResponse | null>(null);
  const [hubRefreshKey, setHubRefreshKey] = useState(0);
  const [aiGuideOpen, setAiGuideOpen] = useState(false);
  const onboardingActive = useOnboardingStore((s) => s.active);
  const onboardingDismissed = useOnboardingStore((s) => s.dismissedAll);
  const onboardingCompleted = useOnboardingStore((s) => s.completedPages);
  const onboardingStep = useOnboardingStore((s) => s.currentStepIndex);
  const autoExpandSection = getActiveAutoExpandSection(
    "settings",
    onboardingActive,
    onboardingDismissed,
    onboardingCompleted,
    onboardingStep
  );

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
    const [dc, gg, wr, st, bk, personas] = await Promise.all([
      discordApi.getStatus().catch(() => null),
      googleApi.getStatus().catch(() => null),
      webRadarApi.getConfig().catch(() => null),
      stickersApi.getConfig().catch(() => null),
      backupApi.getStatus().catch(() => null),
      agentApi.getPersonas().catch(() => []),
    ]);
    if (dc) setDiscordStatus(dc);
    if (gg) setGoogleStatus(gg);
    if (wr) setWebRadarConfig(wr);
    if (st) setStickerConfig(st);
    if (bk) setBackupStatus(bk);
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

        <ExternalIntegrationsSection
          appSettings={appSettings}
          effectiveBotName={effectiveBotName}
          hasActivePack={Boolean(activePack)}
          personalBadge={personalBadge}
          fireflyProbe={fireflyProbe}
          discordStatus={discordStatus}
          googleStatus={googleStatus}
          webRadarConfig={webRadarConfig}
          stickerConfig={stickerConfig}
          backupStatus={backupStatus}
          hasGoogleOAuthCallback={hasGoogleOAuthCallback}
          autoExpandSection={autoExpandSection}
          onSettingsUpdated={handleSettingsUpdated}
          onFireflyProbe={setFireflyProbe}
          onDiscordStatus={setDiscordStatus}
          onGoogleStatus={setGoogleStatus}
          onWebRadarConfig={setWebRadarConfig}
          onStickerConfig={setStickerConfig}
          onBackupStatus={setBackupStatus}
        />
      </WarmInteractiveCard>

      {/* 大分類 2：AI 供應商連線設定 */}
      <WarmInteractiveCard glowTone="terracotta" padding="md" contentClassName="space-y-4">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Bot className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
            <h2 className="text-sm font-extrabold text-[var(--wasat-text)]">AI 供應商連線設定</h2>
            <button
              type="button"
              title="查看 AI 模型設定手冊"
              aria-label="查看 AI 模型設定手冊"
              onClick={() => setAiGuideOpen(true)}
              className="p-1 rounded-lg text-[var(--wasat-text-muted)] hover:text-[#D97757] dark:hover:text-[#E88D6D] hover:bg-[var(--wasat-accent-soft)] transition-colors"
            >
              <BookOpen className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        <SettingsAccordionItem
          title="供應商連線與 API 金鑰管理"
          icon={<KeyRound className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" />}
          badge={providerBadge}
          badgeTone={activeProvider ? "success" : "muted"}
          dataTourId="settings-llm-provider"
          forceOpen={autoExpandSection === "providers"}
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

      <GuideDocModal
        open={aiGuideOpen}
        slug="ai-models-setup"
        title="AI 供應商與五角色模型設定手冊"
        onClose={() => setAiGuideOpen(false)}
      />
    </div>
  );
};
