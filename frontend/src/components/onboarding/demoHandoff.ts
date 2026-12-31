import { useAvatarStore } from "@/stores/useAvatarStore";
import { useOnboardingDemoStore } from "@/stores/useOnboardingDemoStore";
import { useOnboardingStore } from "@/stores/useOnboardingStore";

export async function waitForDomTarget(
  selector: string,
  maxMs: number,
  isCancelled: () => boolean
): Promise<boolean> {
  const start = Date.now();
  while (Date.now() - start < maxMs) {
    if (isCancelled()) return false;
    const el = document.querySelector<HTMLElement>(selector);
    if (el) {
      const r = el.getBoundingClientRect();
      if (r.width > 0 && r.height > 0) return true;
    }
    await new Promise<void>((resolve) => {
      window.setTimeout(resolve, 60);
    });
  }
  return !isCancelled();
}

export function waitNextFrame(): Promise<void> {
  return new Promise<void>((resolve) => {
    window.requestAnimationFrame(() => resolve());
  });
}

interface HandoffArgs {
  isCancelled: () => boolean;
  sleep: (ms: number) => Promise<boolean>;
  onNavigateSettings: () => void;
}

/**
 * Gracefully tears down demo overlays across frames, navigates to Settings,
 * waits until the first onboarding anchor mounts, and hands off to SpotlightCard
 * in a single batched frame so the mascot performs one uninterrupted hop.
 */
export async function runDemoSettingsHandoff({
  isCancelled,
  sleep,
  onNavigateSettings,
}: HandoffArgs): Promise<void> {
  const demo = useOnboardingDemoStore.getState();
  useAvatarStore.getState().setUserTyping(false);
  useAvatarStore.getState().setAgentThinking(false);
  demo.setDemoPatch({
    paused: false,
    typingText: null,
    isThinking: false,
    secondaryHighlightTarget: null,
    caption: "正在無痕收起示範並前往系統設定…",
  });
  await waitNextFrame();
  if (isCancelled()) return;

  demo.setDemoPatch({
    demoPomodoro: null,
    demoTimelineEvent: null,
    demoFocusBonusMin: 0,
  });
  if (!(await sleep(220)) || isCancelled()) return;

  demo.setDemoPatch({
    demoHabit: null,
    demoHeatmapDate: null,
    demoMessages: [],
    revealingMessageId: null,
  });
  onNavigateSettings();
  await waitForDomTarget('[data-tour-id="settings-llm-provider"]', 1200, isCancelled);
  if (isCancelled()) return;

  await waitNextFrame();
  await waitNextFrame();
  if (isCancelled()) return;

  useOnboardingStore.getState().focusPageStep("settings", 0);
  useOnboardingDemoStore.getState().resetDemoState();
}
