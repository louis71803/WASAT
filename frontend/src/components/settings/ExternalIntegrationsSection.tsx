import React, { useState } from "react";
import type { BackupStatusResponse } from "@/api/backup";
import type { DiscordStatusResponse } from "@/api/discord";
import type { GoogleStatusResponse } from "@/api/google";
import type { AppSettingsResponse, ConnectionTestResponse } from "@/api/settings";
import type { StickerConfigResponse } from "@/api/stickers";
import type { WebRadarConfigResponse, WebSearchProvider } from "@/api/webRadar";
import type { SettingsExpandSection } from "@/components/onboarding/tourSteps";
import { AvatarPreviewPanel } from "@/components/settings/AvatarPreviewPanel";
import { BackupRestorePanel, formatBackupBytes } from "@/components/settings/BackupRestorePanel";
import { DiscordChannelPanel } from "@/components/settings/DiscordChannelPanel";
import { FireflySettingsPanel } from "@/components/settings/FireflySettingsPanel";
import { GoogleSyncPanel } from "@/components/settings/GoogleSyncPanel";
import { PersonalProfileBar } from "@/components/settings/PersonalProfileBar";
import { SettingsAccordionItem } from "@/components/settings/SettingsAccordionItem";
import { StickerSettingsPanel } from "@/components/settings/StickerSettingsPanel";
import { WebRadarPanel } from "@/components/settings/WebRadarPanel";
import { CalendarCheck, Flame, Globe, HardDriveDownload, MessageSquare, Save, Smile, Sparkles } from "lucide-react";

const PERSONAL_FORM_ID = "wasat-personal-profile-form";
const WEB_PROVIDER_LABELS: Record<WebSearchProvider, string> = {
  rss_only: "免費新聞",
  tavily: "Tavily",
  brave: "Brave",
  searxng: "SearXNG",
};

interface ExternalIntegrationsSectionProps {
  appSettings: AppSettingsResponse;
  effectiveBotName: string;
  hasActivePack: boolean;
  personalBadge: string;
  fireflyProbe: ConnectionTestResponse | null;
  discordStatus: DiscordStatusResponse | null;
  googleStatus: GoogleStatusResponse | null;
  webRadarConfig: WebRadarConfigResponse | null;
  stickerConfig: StickerConfigResponse | null;
  backupStatus: BackupStatusResponse | null;
  hasGoogleOAuthCallback: boolean;
  autoExpandSection?: SettingsExpandSection | null;
  onSettingsUpdated: (updated: AppSettingsResponse) => void;
  onFireflyProbe: (res: ConnectionTestResponse) => void;
  onDiscordStatus: (status: DiscordStatusResponse) => void;
  onGoogleStatus: (status: GoogleStatusResponse) => void;
  onWebRadarConfig: (cfg: WebRadarConfigResponse) => void;
  onStickerConfig: (cfg: StickerConfigResponse) => void;
  onBackupStatus: (status: BackupStatusResponse) => void;
}

export const ExternalIntegrationsSection: React.FC<ExternalIntegrationsSectionProps> = ({
  appSettings,
  effectiveBotName,
  hasActivePack,
  personalBadge,
  fireflyProbe,
  discordStatus,
  googleStatus,
  webRadarConfig,
  stickerConfig,
  backupStatus,
  hasGoogleOAuthCallback,
  autoExpandSection = null,
  onSettingsUpdated,
  onFireflyProbe,
  onDiscordStatus,
  onGoogleStatus,
  onWebRadarConfig,
  onStickerConfig,
  onBackupStatus,
}) => {
  const [personalSaving, setPersonalSaving] = useState(false);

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

  const stickerBadge =
    stickerConfig && stickerConfig.enabled && stickerConfig.frequency_mode !== "off"
      ? `${stickerConfig.effective_tier} · EMA ${stickerConfig.user_ema.toFixed(2)}`
      : "已關閉";

  const backupBadge = backupStatus
    ? `${formatBackupBytes(backupStatus.db_size_bytes)} · ${backupStatus.snapshots.length} 份快照`
    : "載入中";

  return (
    <div className="space-y-2.5">
      <SettingsAccordionItem
        title="個人與夥伴設定"
        icon={<Sparkles className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />}
        badge={personalBadge}
        badgeTone={hasActivePack ? "accent" : "muted"}
        dataTourId="settings-companion"
        forceOpen={autoExpandSection === "companion"}
        keepMounted
      >
        <div className="space-y-4">
          <PersonalProfileBar
            initial={appSettings}
            formId={PERSONAL_FORM_ID}
            hideSubmitButton
            onSavingChange={setPersonalSaving}
            onUpdated={onSettingsUpdated}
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

      <div data-tour-id="settings-external-integrations" className="space-y-2.5">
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
          onUpdated={onSettingsUpdated}
          onProbeResult={onFireflyProbe}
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
        <DiscordChannelPanel embedded onStatusChange={onDiscordStatus} />
      </SettingsAccordionItem>

      <SettingsAccordionItem
        title="Google 日曆與待辦"
        icon={<CalendarCheck className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" />}
        badge={googleBadge}
        badgeTone={googleStatus?.connected ? "success" : "muted"}
        defaultOpen={hasGoogleOAuthCallback}
      >
        <GoogleSyncPanel embedded onStatusChange={onGoogleStatus} />
      </SettingsAccordionItem>

      <SettingsAccordionItem
        title="連網搜尋與新鮮事"
        icon={<Globe className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" />}
        badge={webRadarBadge}
        badgeTone={webRadarConfig?.enabled ? "success" : "muted"}
      >
        <WebRadarPanel onConfigChange={onWebRadarConfig} />
      </SettingsAccordionItem>

      <SettingsAccordionItem
        title="貼圖與梗圖互動"
        icon={<Smile className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />}
        badge={stickerBadge}
        badgeTone={
          stickerConfig && stickerConfig.enabled && stickerConfig.frequency_mode !== "off"
            ? "accent"
            : "muted"
        }
      >
        <StickerSettingsPanel onConfigChange={onStickerConfig} />
      </SettingsAccordionItem>
      </div>

      <SettingsAccordionItem
        title="資料備份與還原"
        icon={<HardDriveDownload className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" />}
        badge={backupBadge}
        badgeTone={backupStatus && backupStatus.snapshots.length > 0 ? "success" : "muted"}
        dataTourId="settings-backup"
        forceOpen={autoExpandSection === "backup"}
      >
        <BackupRestorePanel status={backupStatus} onStatusChange={onBackupStatus} />
      </SettingsAccordionItem>
    </div>
  );
};
