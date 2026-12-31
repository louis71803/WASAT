import { create } from "zustand";
import type { MessageItem } from "@/api/agent";
import type { HabitResponse } from "@/api/habits";
import type { PomodoroStatusResponse, TimelineEventItem } from "@/api/scheduler";
import { useAvatarStore } from "@/stores/useAvatarStore";
import {
  buildDemoHabit,
  DEMO_HABIT_ID,
  DEMO_TIMELINE_EVENT_ID,
  getLocalTodayYMD,
  mergeDemoConversation,
  mergeDemoHabits,
  mergeDemoHeatmap,
  mergeDemoTimeline,
  toActivePomodoroState,
} from "@/stores/onboardingDemoHelpers";

export {
  buildDemoHabit,
  DEMO_HABIT_ID,
  DEMO_TIMELINE_EVENT_ID,
  getLocalTodayYMD,
  mergeDemoConversation,
  mergeDemoHabits,
  mergeDemoHeatmap,
  mergeDemoTimeline,
  toActivePomodoroState,
};

export type DemoAct = 1 | 2 | 3 | 4;

export interface OnboardingDemoState {
  active: boolean;
  paused: boolean;
  act: DemoAct;
  caption: string;
  highlightTarget: string | null;
  secondaryHighlightTarget: string | null;
  typingText: string | null;
  isThinking: boolean;
  demoMessages: MessageItem[];
  revealingMessageId: number | null;
  demoHabit: HabitResponse | null;
  demoHeatmapDate: string | null;
  demoPomodoro: PomodoroStatusResponse | null;
  demoTimelineEvent: TimelineEventItem | null;
  demoFocusBonusMin: number;
  startRequestSeq: number;
  requestStartDemo: () => void;
  setDemoPatch: (patch: Partial<OnboardingDemoState>) => void;
  togglePause: () => void;
  triggerDemoHabitCheckin: () => void;
  resetDemoState: () => void;
}

const INITIAL_DEMO_DATA = {
  active: false,
  paused: false,
  act: 1 as DemoAct,
  caption: "",
  highlightTarget: null as string | null,
  secondaryHighlightTarget: null as string | null,
  typingText: null as string | null,
  isThinking: false,
  demoMessages: [] as MessageItem[],
  revealingMessageId: null as number | null,
  demoHabit: null as HabitResponse | null,
  demoHeatmapDate: null as string | null,
  demoPomodoro: null as PomodoroStatusResponse | null,
  demoTimelineEvent: null as TimelineEventItem | null,
  demoFocusBonusMin: 0,
};

export const useOnboardingDemoStore = create<OnboardingDemoState>((set, get) => ({
  ...INITIAL_DEMO_DATA,
  startRequestSeq: 0,

  requestStartDemo: () => set((s) => ({ startRequestSeq: s.startRequestSeq + 1 })),
  setDemoPatch: (patch) => set(patch),
  togglePause: () => set((s) => ({ paused: !s.paused })),

  triggerDemoHabitCheckin: () => {
    const cur = get().demoHabit;
    if (!cur || cur.today_count >= cur.target_per_day) return;
    set({ demoHabit: buildDemoHabit(true), demoHeatmapDate: getLocalTodayYMD() });
    useAvatarStore.getState().triggerLifeEvent("habit", { streak: 1, weeklyGoalJustMet: false });
  },

  resetDemoState: () => {
    useAvatarStore.getState().setUserTyping(false);
    useAvatarStore.getState().setAgentThinking(false);
    set(INITIAL_DEMO_DATA);
  },
}));
