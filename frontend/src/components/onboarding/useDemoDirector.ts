import { useCallback, useEffect, useRef } from "react";
import type { NavTab } from "@/components/layout/Sidebar";
import { runDemoSettingsHandoff } from "@/components/onboarding/demoHandoff";
import {
  buildDemoAssistantMessage,
  buildDemoPomodoroFrame,
  buildDemoTimelineFocusEvent,
  buildDemoUserMessage,
  DEMO_POMO_AVATAR_FRAMES,
  DEMO_POMO_CARD_FRAMES,
  DEMO_PROMPT,
  pickDemoExpression,
} from "@/components/onboarding/demoScriptPayloads";
import { useAvatarStore } from "@/stores/useAvatarStore";
import {
  buildDemoHabit,
  useOnboardingDemoStore,
  type DemoAct,
} from "@/stores/useOnboardingDemoStore";
import { useOnboardingStore } from "@/stores/useOnboardingStore";

const TRANSITION_BUFFER_SEC = 5;

interface UseDemoDirectorArgs {
  onNavigateTab: (tab: NavTab) => void;
  onForceAgentChat: () => void;
  onForceTimelineMain: () => void;
  onForceHabitsMain?: () => void;
}

export function useDemoDirector({
  onNavigateTab,
  onForceAgentChat,
  onForceTimelineMain,
  onForceHabitsMain,
}: UseDemoDirectorArgs) {
  const startRequestSeq = useOnboardingDemoStore((s) => s.startRequestSeq);
  const demoActive = useOnboardingDemoStore((s) => s.active);
  const runTokenRef = useRef(0);
  const handledSeqRef = useRef(0);
  const prevStageExpandedRef = useRef<boolean | null>(null);
  const navRef = useRef({ onNavigateTab, onForceAgentChat, onForceTimelineMain, onForceHabitsMain });
  navRef.current = { onNavigateTab, onForceAgentChat, onForceTimelineMain, onForceHabitsMain };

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

  const waitWithBuffer = useCallback(
    async (baseCaption: string, nextLabel: string, token: number): Promise<boolean> => {
      const patch = useOnboardingDemoStore.getState().setDemoPatch;
      for (let sec = TRANSITION_BUFFER_SEC; sec >= 1; sec -= 1) {
        patch({ caption: `${baseCaption}（${sec}s 後前往${nextLabel}）` });
        if (!(await sleep(1000, token))) return false;
      }
      return runTokenRef.current === token;
    },
    [sleep]
  );

  const restoreAvatarStage = useCallback(() => {
    if (prevStageExpandedRef.current !== null) {
      useAvatarStore.getState().setChatStageExpanded(prevStageExpandedRef.current);
      prevStageExpandedRef.current = null;
    }
  }, []);

  const stopDemo = useCallback(
    (handoffToSettings = false) => {
      const token = ++runTokenRef.current;
      restoreAvatarStage();
      if (!handoffToSettings) {
        useOnboardingDemoStore.getState().resetDemoState();
        return;
      }
      if (!useOnboardingDemoStore.getState().active) {
        navRef.current.onNavigateTab("settings");
        useOnboardingStore.getState().focusPageStep("settings", 0);
        return;
      }
      void runDemoSettingsHandoff({
        isCancelled: () => runTokenRef.current !== token,
        sleep: (ms) => sleep(ms, token),
        onNavigateSettings: () => navRef.current.onNavigateTab("settings"),
      });
    },
    [restoreAvatarStage, sleep]
  );

  const runFromAct = useCallback(
    async (startAct: DemoAct) => {
      const token = ++runTokenRef.current;
      const patch = useOnboardingDemoStore.getState().setDemoPatch;
      const avatar = useAvatarStore.getState();
      useOnboardingDemoStore.getState().resetDemoState();
      patch({ active: true, paused: false, act: startAct });
      const pomoStartIso = new Date().toISOString();

      if (startAct <= 1) {
        if (avatar.activePack && !avatar.chatStageExpanded) {
          prevStageExpandedRef.current = avatar.chatStageExpanded;
          avatar.setChatStageExpanded(true);
        }
        navRef.current.onForceAgentChat();
        navRef.current.onNavigateTab("agent");
        patch({
          act: 1,
          highlightTarget: "agent-chat-input",
          secondaryHighlightTarget: null,
          caption: "一句話自然交代建習慣與專注番茄鐘",
          typingText: "",
        });
        if (!(await sleep(600, token))) return;
        avatar.setUserTyping(true);
        avatar.applyPerformanceCue({
          expression: pickDemoExpression(avatar.activePack, ["smile", "playful"]),
          motion: "Tilt",
          loop: "Listening",
          holdMs: 6500,
        });
        for (let i = 1; i <= DEMO_PROMPT.length; i += 1) {
          patch({ typingText: DEMO_PROMPT.slice(0, i) });
          if (!(await sleep(45, token))) return;
        }
        if (!(await sleep(500, token))) return;
        avatar.setUserTyping(false);
        avatar.setAgentThinking(true);
        avatar.applyPerformanceCue({
          expression: pickDemoExpression(avatar.activePack, ["surprised", "smile"]),
          motion: "Tilt",
          loop: "Thinking",
          holdMs: 1300,
        });
        const userMsg = buildDemoUserMessage();
        patch({
          typingText: "",
          isThinking: true,
          highlightTarget: "agent-main-stage",
          caption: "2.5D 夥伴思考並自動呼叫工具執行",
          demoMessages: [userMsg],
        });
        if (!(await sleep(1300, token))) return;
        avatar.setAgentThinking(false);
        avatar.applyPerformanceCue({
          expression: pickDemoExpression(avatar.activePack, ["fang_happy", "laugh", "smile"]),
          motion: "Bounce",
          outerParticle: "sparkle",
          holdMs: 10000,
        });
        patch({
          isThinking: false,
          demoMessages: [userMsg, buildDemoAssistantMessage()],
          revealingMessageId: -9002,
          demoPomodoro: buildDemoPomodoroFrame(1500, pomoStartIso, false),
          caption: "夥伴開心回覆並附上工具回執，頭像外緣同步亮起番茄鐘綠環！",
        });
        if (!(await sleep(2200, token))) return;
        if (!(await waitWithBuffer("夥伴回覆完成、綠環已亮起", "習慣追蹤頁", token))) return;
      }

      if (startAct <= 2) {
        navRef.current.onForceHabitsMain?.();
        navRef.current.onNavigateTab("habits");
        patch({
          act: 2,
          highlightTarget: "habits-list",
          secondaryHighlightTarget: "sidebar-avatar-dock",
          caption: "新習慣已出現在清單，準備示範一鍵打卡",
          demoHabit: buildDemoHabit(false),
          demoHeatmapDate: null,
          demoPomodoro: buildDemoPomodoroFrame(1380, pomoStartIso, false),
        });
        if (!(await sleep(1800, token))) return;
        useOnboardingDemoStore.getState().triggerDemoHabitCheckin();
        patch({
          caption: "打卡達標！左下角 2.5D 夥伴與卡片上的小精靈同步開心慶祝 ✨",
        });
        if (!(await sleep(2800, token))) return;
        patch({
          highlightTarget: "habits-heatmap",
          secondaryHighlightTarget: "sidebar-avatar-dock",
          caption: "年度 365 天熱力圖今日方格即時點亮",
        });
        if (!(await waitWithBuffer("熱力圖已點亮", "時間線頁", token))) return;
      }

      if (startAct <= 3) {
        navRef.current.onForceTimelineMain();
        navRef.current.onNavigateTab("timeline");
        useAvatarStore.getState().applyPerformanceCue({
          expression: pickDemoExpression(useAvatarStore.getState().activePack, ["wink", "smile"]),
          motion: "Tilt",
          outerParticle: "sparkle",
          holdMs: 9000,
        });
        patch({
          act: 3,
          highlightTarget: "timeline-pomodoro",
          secondaryHighlightTarget: "sidebar-avatar-dock",
          caption: "專注番茄鐘與左下角頭像同步亮起！觀察頭像外緣鼠尾草綠進度環縮減 🍅",
          demoTimelineEvent: null,
          demoFocusBonusMin: 0,
        });
        for (const rem of [...DEMO_POMO_CARD_FRAMES, ...DEMO_POMO_AVATAR_FRAMES]) {
          patch({ demoPomodoro: buildDemoPomodoroFrame(rem, pomoStartIso, false) });
          if (!(await sleep(850, token))) return;
        }
        useAvatarStore.getState().applyPerformanceCue({
          expression: pickDemoExpression(useAvatarStore.getState().activePack, ["starry", "laugh", "smile"]),
          motion: "Bounce",
          outerParticle: "heart",
          holdMs: 9500,
        });
        patch({
          demoPomodoro: buildDemoPomodoroFrame(0, pomoStartIso, true),
          demoFocusBonusMin: 25,
          demoTimelineEvent: buildDemoTimelineFocusEvent(),
          highlightTarget: "timeline-kpis",
          secondaryHighlightTarget: "sidebar-avatar-dock",
          caption: "專注完成！KPI 專注時數跳升、圖表與時間軸同步寫入",
        });
        if (!(await sleep(2200, token))) return;
        patch({ highlightTarget: "timeline-events", secondaryHighlightTarget: "sidebar-avatar-dock" });
        if (!(await waitWithBuffer("時間軸已寫入示範專注紀錄", "系統設定頁", token))) return;
      }

      patch({
        act: 4,
        highlightTarget: null,
        secondaryHighlightTarget: null,
        caption: "正在無痕清除示範番茄鐘與時間軸紀錄…",
        demoPomodoro: null,
        demoTimelineEvent: null,
        demoFocusBonusMin: 0,
      });
      if (!(await sleep(850, token))) return;
      patch({
        caption: "已清空全部示範資料，畫面已完全復原！",
        demoHabit: null,
        demoHeatmapDate: null,
        demoMessages: [],
        revealingMessageId: null,
      });
      if (!(await sleep(950, token))) return;
      patch({ caption: "準備前往系統設定，貼上 API Key 即可開始 ✨" });
      if (!(await sleep(850, token))) return;
      stopDemo(true);
    },
    [sleep, waitWithBuffer, stopDemo]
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
    restoreAvatarStage();
    useOnboardingDemoStore.getState().resetDemoState();
  }, [restoreAvatarStage]);

  return { startDemo, stopDemo, nextAct };
}
