import React from "react";
import { Sun, Moon, Radio, Terminal, Sparkles, Compass } from "lucide-react";
import { useAppStore } from "@/stores/useAppStore";
import { useCubicStore } from "@/stores/useCubicStore";
import { useMascotStore, type MascotColorMode } from "@/stores/useMascotStore";
import { useOnboardingDemoStore } from "@/stores/useOnboardingDemoStore";
import { useOnboardingStore } from "@/stores/useOnboardingStore";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";

const MASCOT_COLOR_OPTIONS: WarmSelectOption[] = [
  { value: "auto", label: "跟隨夥伴" },
  { value: "warm", label: "通用暖陽" },
  { value: "castor", label: "Castor" },
  { value: "pollux", label: "Pollux" },
];

interface Props {
  embedded?: boolean;
  onJumpToCubic?: () => void;
}

export const SettingsAppearanceBar: React.FC<Props> = ({ embedded = false, onJumpToCubic }) => {
  const { darkMode, setDarkMode, appEnv, fireflyTarget } = useAppStore();
  const { connected, state } = useCubicStore();
  const {
    enabled: mascotEnabled,
    colorMode: mascotColorMode,
    setEnabled: setMascotEnabled,
    setColorMode: setMascotColorMode,
  } = useMascotStore();
  const startTour = useOnboardingStore((s) => s.startTour);
  const requestStartDemo = useOnboardingDemoStore((s) => s.requestStartDemo);

  const handleCubicClick = () => {
    if (onJumpToCubic) {
      onJumpToCubic();
      return;
    }
    document.getElementById("cubic-simulator")?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  };

  const barContent = (
    <div data-tour-id="settings-appearance-bar" className="flex flex-wrap items-center justify-between gap-3">
      {/* Appearance Mode Segmented Switch */}
      <div className="flex flex-wrap items-center gap-3">
        {!embedded && (
          <div>
            <span className="text-xs font-extrabold text-[var(--wasat-text)] block">
              外觀與終端狀態
            </span>
            <span className="text-[11px] text-[var(--wasat-text-muted)]">
              切換淺色／深色暖系主題，並即時檢視 HoloCubic 連線狀態
            </span>
          </div>
        )}

        <div
          role="group"
          aria-label="外觀主題切換"
          className="inline-flex items-center gap-1 p-1 rounded-xl bg-[var(--wasat-surface-muted)] border border-[var(--wasat-border)]"
        >
          <button
            type="button"
            onClick={() => setDarkMode(false)}
            aria-pressed={!darkMode}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition-all ${
              !darkMode
                ? "bg-[var(--wasat-surface)] text-[#D97757] shadow-sm ring-1 ring-[var(--wasat-border)]"
                : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
            }`}
          >
            <Sun className="w-3.5 h-3.5" />
            <span>暖陽淺色</span>
          </button>
          <button
            type="button"
            onClick={() => setDarkMode(true)}
            aria-pressed={darkMode}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition-all ${
              darkMode
                ? "bg-[var(--wasat-surface)] text-[#E88D6D] shadow-sm ring-1 ring-[var(--wasat-border)]"
                : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
            }`}
          >
            <Moon className="w-3.5 h-3.5" />
            <span>暖炭深色</span>
          </button>
        </div>

        {/* Minimalist Pixel Mascot Toggle + Palette */}
        <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded-xl bg-[var(--wasat-surface-muted)] border border-[var(--wasat-border)]">
          <label className="inline-flex items-center gap-1.5 text-xs font-bold text-[var(--wasat-text)] cursor-pointer select-none">
            <input
              type="checkbox"
              checked={mascotEnabled}
              onChange={(e) => setMascotEnabled(e.target.checked)}
              className="w-3.5 h-3.5 rounded cursor-pointer"
            />
            <Sparkles className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
            <span>邊框小精靈</span>
          </label>
          {mascotEnabled && (
            <WarmSelect
              size="sm"
              ariaLabel="邊框小精靈配色"
              value={mascotColorMode}
              options={MASCOT_COLOR_OPTIONS}
              onChange={(v) => setMascotColorMode(v as MascotColorMode)}
              className="w-[104px] py-1 text-[11px] font-semibold"
            />
          )}
        </div>

        <button
          type="button"
          onClick={() => startTour("settings")}
          title="重新啟動分頁互動式新手引導"
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold bg-[var(--wasat-surface-muted)] hover:bg-[var(--wasat-accent-soft)] border border-[var(--wasat-border)] text-[var(--wasat-text)] hover:text-[#D97757] dark:hover:text-[#E88D6D] transition-colors"
        >
          <Compass className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
          <span>新手引導</span>
        </button>

        <button
          type="button"
          onClick={requestStartDemo}
          title="免 API Key 體驗 30 秒跨頁互動示範（零寫入真實資料）"
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold bg-[#4F8A6E]/[0.12] hover:bg-[#4F8A6E]/20 dark:bg-[#6EB08F]/[0.16] border border-[#4F8A6E]/25 text-[#3B6D55] dark:text-[#8FC9AA] transition-colors"
        >
          <Sparkles className="w-3.5 h-3.5" />
          <span>互動示範</span>
        </button>
      </div>

      {/* Right: HoloCubic Live Badge + Dev Environment Info */}
      <div className="flex flex-wrap items-center gap-2.5">
        {appEnv === "development" && (
          <div
            title="開發環境連線資訊（正式環境將自動隱藏）"
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl text-[11px] font-mono bg-amber-500/10 text-amber-700 dark:text-amber-300 border border-amber-500/25"
          >
            <Terminal className="w-3.5 h-3.5 shrink-0" />
            <span className="font-bold">DEV</span>
            {fireflyTarget && (
              <span className="opacity-80 hidden sm:inline">· {fireflyTarget}</span>
            )}
          </div>
        )}

        <button
          type="button"
          onClick={handleCubicClick}
          title="點擊捲動至 HoloCubic 模擬測試面板"
          className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl text-xs font-semibold bg-[var(--wasat-surface-muted)] hover:bg-[var(--wasat-accent-soft)] border border-[var(--wasat-border)] transition-colors"
        >
          <span
            className={`w-2 h-2 rounded-full shrink-0 ${
              connected
                ? "bg-[#4F8A6E] dark:bg-[#6EB08F] shadow-[0_0_6px_rgba(79,138,110,0.75)]"
                : "bg-amber-500 animate-pulse"
            }`}
          />
          <Radio className="w-3.5 h-3.5 text-[var(--wasat-text-muted)]" />
          <span className="font-mono text-[var(--wasat-text)]">
            {connected ? "HoloCubic 已連線" : "重連中"}
          </span>
          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded-md bg-[var(--wasat-surface)] text-[var(--wasat-text-muted)] border border-[var(--wasat-border)]">
            {state}
          </span>
        </button>
      </div>
    </div>
  );

  if (embedded) return barContent;

  return (
    <WarmInteractiveCard glowTone="neutral" padding="md">
      {barContent}
    </WarmInteractiveCard>
  );
};
