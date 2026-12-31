import { useCallback, useEffect, useRef } from "react";
import type { NavTab } from "@/components/layout/Sidebar";
import {
  buildDemoAssistantMessage,
  buildDemoPomodoroFrame,
  buildDemoTimelineFocusEvent,
  buildDemoUserMessage,
  DEMO_POMO_FRAMES,
  DEMO_PROMPT,
} from "@/components/onboarding/demoScriptPayloads";
import { useAvatarStore } from "@/stores/useAvatarStore";
import {
  buildDemoHabit,
  useOnboardingDemoStore,
  type DemoAct,
} from "@/stores/useOnboardingDemoStore";
import { useOnboardingStore } from "@/stores/useOnboardingStore";

interface UseDemoDirectorArgs {
  onNavigateTab: (tab: NavTab) => void;
  onForceAgentChat: () => void;
  onForceTimelineMain: () => void;
}

export function useDemoDirector({
  onNavigateTab,
  onForceAgentChat,
  onForceTimelineMain,
}: UseDemoDirectorArgs) {
  const startRequestSeq = useOnboardingDemoStore((s) => s.startRequestSeq);
  const demoActive = useOnboardingDemoStore((s) => s.active);
  const runTokenRef = useRef(0);
  const handledSeqRef = useRef(0);
  const navRef = useRef({ onNavigateTab, onForceAgentChat, onForceTimelineMain });
  navRef.current = { onNavigateTab, onForceAgentChat, onForceTimelineMain };

  const sleep = useCallback(async (ms: number, token: number): Promise<boolean> => {
    let elapsed = 0;
    const stepMs = 60;
    while (elapsed < ms) {
      if (runTokenRef.current !== token) return false;
      await new Promise<void>((resolve) => {
        window.setTimeout(resolve, stepMs);
      });
      if (runTokenRef.current !== token) return false;
      if (!useOnboardingDemoStore.getState().paused) elapsed += stepMs;
    }
    return runTokenRef.current === token;
  }, []);

  const stopDemo = useCallback((handoffToSettings = false) => {
    runTokenRef.current += 1;
    useOnboardingDemoStore.getState().resetDemoState();
    if (handoffToSettings) {
      navRef.current.onNavigateTab("settings");
      useOnboardingStore.getState().focusPageStep("settings", 0);
    }
  }, []);

  const runFromAct = useCallback(
    async (startAct: DemoAct) => {
      const token = ++runTokenRef.current;
      const patch = useOnboardingDemoStore.getState().setDemoPatch;
      const avatar = useAvatarStore.getState();
      useOnboardingDemoStore.getState().resetDemoState();
      patch({ active: true, paused: false, act: startAct });

      if (startAct <= 1) {
        navRef.current.onForceAgentChat();
        navRef.current.onNavigateTab("agent");
        patch({
          act: 1,
          highlightTarget: "agent-chat-input",
          caption: "一句話自然交代建習慣與專注番茄鐘",
          typingText: "",
        });
        if (!(await sleep(480, token))) return;
        avatar.setUserTyping(true);
        for (let i = 1; i <= DEMO_PROMPT.length; i += 1) {
          patch({ typingText: DEMO_PROMPT.slice(0, i) });
          if (!(await sleep(42, token))) return;
        }
        if (!(await sleep(420, token))) return;
        avatar.setUserTyping(false);
        avatar.setAgentThinking(true);
        const userMsg = buildDemoUserMessage();
        patch({
          typingText: "",
          isThinking: true,
          highlightTarget: "agent-main-stage",
          caption: "2.5D 夥伴思考並自動呼叫工具執行",
          demoMessages: [userMsg],
        });
        if (!(await sleep(950, token))) return;
        avatar.setAgentThinking(false);
        patch({
          isThinking: false,
          caption: "夥伴分段氣泡回覆並附上真實工具回執",
          demoMessages: [userMsg, buildDemoAssistantMessage()],
          revealingMessageId: -9002,
        });
        if (!(await sleep(3600, token))) return;
      }

      if (startAct <= 2) {
        navRef.current.onNavigateTab("habits");
        patch({
          act: 2,
          highlightTarget: "habits-list",
          caption: "新習慣已出現在清單，準備示範一鍵打卡",
          demoHabit: buildDemoHabit(false),
          demoHeatmapDate: null,
        });
        if (!(await sleep(1400, token))) return;
        useOnboardingDemoStore.getState().triggerDemoHabitCheckin();
        patch({ caption: "打卡達標！進度滿格、夥伴與小精靈同步慶祝" });
        if (!(await sleep(1600, token))) return;
        patch({ highlightTarget: "habits-heatmap", caption: "年度 365 天熱力圖今日方格即時點亮" });
        if (!(await sleep(2200, token))) return;
      }

      if (startAct <= 3) {
        navRef.current.onForceTimelineMain();
        navRef.current.onNavigateTab("timeline");
        const startIso = new Date().toISOString();
        patch({
          act: 3,
          highlightTarget: "timeline-pomodoro",
          caption: "番茄鐘啟動加速倒數，左下角頭像外緣同步亮起綠環！",
          demoTimelineEvent: null,
          demoFocusBonusMin: 0,
        });
        for (const rem of DEMO_POMO_FRAMES) {
          patch({ demoPomodoro: buildDemoPomodoroFrame(rem, startIso, false) });
          if (!(await sleep(480, token))) return;
        }
        patch({
          demoPomodoro: buildDemoPomodoroFrame(0, startIso, true),
          demoFocusBonusMin: 25,
          demoTimelineEvent: buildDemoTimelineFocusEvent(),
          highlightTarget: "timeline-kpis",
          caption: "專注完成！KPI 時數跳升、圖表與時間軸同步紀錄",
        });
        useAvatarStore.getState().applyPerformanceCue({ expression: "smile", motion: "Nod", holdMs: 3200 });
        if (!(await sleep(1600, token))) return;
        patch({ highlightTarget: "timeline-events" });
        if (!(await sleep(2000, token))) return;
      }

      patch({ act: 4, highlightTarget: null, caption: "無痕清空全部示範資料，為你交棒至設定頁！" });
      if (!(await sleep(750, token))) return;
      stopDemo(true);
    },
    [sleep, stopDemo]
  );

  const startDemo = useCallback(() => { void runFromAct(1); }, [runFromAct]);

  const nextAct = useCallback(() => {
    const cur = useOnboardingDemoStore.getState().act;
    if (cur >= 4) { stopDemo(true); return; }
    void runFromAct((cur + 1) as DemoAct);
  }, [runFromAct, stopDemo]);

  useEffect(() => {
    if (startRequestSeq === 0 || startRequestSeq === handledSeqRef.current) return;
    handledSeqRef.current = startRequestSeq;
    startDemo();
  }, [startRequestSeq, startDemo]);

  useEffect(() => {
    if (!demoActive) return;
    const onKeyDown = (e: KeyboardEvent) => { if (e.key === "Escape") stopDemo(false); };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [demoActive, stopDemo]);

  useEffect(() => () => {
    runTokenRef.current += 1;
    useOnboardingDemoStore.getState().resetDemoState();
  }, []);

  return { startDemo, stopDemo, nextAct };
}
