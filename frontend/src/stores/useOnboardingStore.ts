import { create } from "zustand";
import type { NavTab } from "@/components/layout/Sidebar";

const STORAGE_KEY = "wasat_onboarding_v1";
export const ALL_TOUR_PAGES: readonly NavTab[] = [
  "dashboard",
  "settings",
  "agent",
  "timeline",
  "habits",
];

export const TOUR_PAGE_LABELS: Record<NavTab, string> = {
  dashboard: "總覽",
  settings: "系統設定",
  agent: "對話與日記",
  timeline: "時間線",
  habits: "習慣追蹤",
};

interface PersistedOnboarding {
  active: boolean;
  dismissedAll: boolean;
  completedPages: Record<string, boolean>;
}

function loadPersisted(): PersistedOnboarding {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return { active: false, dismissedAll: false, completedPages: {} };
    const parsed: unknown = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object") {
      return { active: false, dismissedAll: false, completedPages: {} };
    }
    const rec = parsed as Record<string, unknown>;
    const completedPages: Record<string, boolean> = {};
    if (rec.completedPages && typeof rec.completedPages === "object") {
      for (const [k, v] of Object.entries(rec.completedPages as Record<string, unknown>)) {
        if (typeof v === "boolean") completedPages[k] = v;
      }
    }
    return {
      active: Boolean(rec.active),
      dismissedAll: Boolean(rec.dismissedAll),
      completedPages,
    };
  } catch {
    return { active: false, dismissedAll: false, completedPages: {} };
  }
}

function savePersisted(data: PersistedOnboarding): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(data));
  } catch {
    // ignore storage errors
  }
}

export function areAllPagesCompleted(completedPages: Record<string, boolean>): boolean {
  return ALL_TOUR_PAGES.every((page) => Boolean(completedPages[page]));
}

export function getNextIncompletePage(
  currentPage: NavTab,
  completedPages: Record<string, boolean>,
  featureHabitsEnabled: boolean
): NavTab | null {
  const candidates = ALL_TOUR_PAGES.filter(
    (p) => p !== currentPage && (p !== "habits" || featureHabitsEnabled)
  );
  return candidates.find((p) => !completedPages[p]) ?? null;
}

interface OnboardingState {
  active: boolean;
  dismissedAll: boolean;
  completedPages: Record<string, boolean>;
  currentStepIndex: number;
  currentPageKey: NavTab;
  initialEvaluated: boolean;
  hasConfiguredProvider: boolean;
  evaluateInitialOnboarding: (providerCount: number) => void;
  syncPage: (pageKey: NavTab) => void;
  startTour: (pageKey?: NavTab) => void;
  focusPageStep: (pageKey: NavTab, stepIndex?: number) => void;
  jumpToStep: (stepIndex: number) => void;
  nextStep: (totalSteps: number, pageKey: NavTab) => void;
  prevStep: () => void;
  completeCurrentPage: (pageKey: NavTab) => void;
  skipCurrentPage: (pageKey: NavTab) => void;
  dismissAll: () => void;
}

const initial = loadPersisted();

export const useOnboardingStore = create<OnboardingState>((set, get) => ({
  active: initial.dismissedAll ? false : initial.active,
  dismissedAll: initial.dismissedAll,
  completedPages: initial.completedPages,
  currentStepIndex: 0,
  currentPageKey: "dashboard",
  initialEvaluated: false,
  hasConfiguredProvider: false,

  evaluateInitialOnboarding: (providerCount) => {
    const state = get();
    const hasProvider = providerCount > 0;
    if (state.initialEvaluated) {
      if (state.hasConfiguredProvider !== hasProvider) {
        set({ hasConfiguredProvider: hasProvider });
      }
      return;
    }
    if (state.dismissedAll || areAllPagesCompleted(state.completedPages)) {
      set({ initialEvaluated: true, hasConfiguredProvider: hasProvider, active: false });
      return;
    }
    const nextActive = state.active || providerCount === 0;
    if (nextActive !== state.active) {
      savePersisted({ active: nextActive, dismissedAll: false, completedPages: state.completedPages });
    }
    set({
      initialEvaluated: true,
      hasConfiguredProvider: hasProvider,
      active: nextActive,
      currentStepIndex: nextActive ? 0 : state.currentStepIndex,
    });
  },

  syncPage: (pageKey) => {
    if (get().currentPageKey === pageKey) return;
    set({ currentPageKey: pageKey, currentStepIndex: 0 });
  },

  startTour: (pageKey) => {
    savePersisted({ active: true, dismissedAll: false, completedPages: {} });
    set((s) => ({
      active: true,
      dismissedAll: false,
      completedPages: {},
      currentStepIndex: 0,
      currentPageKey: pageKey ?? s.currentPageKey,
      initialEvaluated: true,
    }));
  },

  focusPageStep: (pageKey, stepIndex = 0) => {
    const state = get();
    const nextCompleted = { ...state.completedPages };
    delete nextCompleted[pageKey];
    savePersisted({ active: true, dismissedAll: false, completedPages: nextCompleted });
    set({
      active: true,
      dismissedAll: false,
      completedPages: nextCompleted,
      currentPageKey: pageKey,
      currentStepIndex: Math.max(0, stepIndex),
      initialEvaluated: true,
    });
  },

  jumpToStep: (stepIndex) => set({ currentStepIndex: Math.max(0, stepIndex) }),

  nextStep: (totalSteps, pageKey) => {
    const state = get();
    if (state.currentStepIndex + 1 < totalSteps) {
      set({ currentStepIndex: state.currentStepIndex + 1 });
      return;
    }
    get().completeCurrentPage(pageKey);
  },

  prevStep: () => set((s) => ({ currentStepIndex: Math.max(0, s.currentStepIndex - 1) })),

  completeCurrentPage: (pageKey) => {
    const state = get();
    const nextCompleted = { ...state.completedPages, [pageKey]: true };
    const allDone = areAllPagesCompleted(nextCompleted);
    const nextActive = allDone ? false : state.active;
    savePersisted({ active: nextActive, dismissedAll: false, completedPages: nextCompleted });
    set({
      completedPages: nextCompleted,
      currentStepIndex: 0,
      active: nextActive,
    });
  },

  skipCurrentPage: (pageKey) => {
    get().completeCurrentPage(pageKey);
  },

  dismissAll: () => {
    savePersisted({ active: false, dismissedAll: true, completedPages: get().completedPages });
    set({ active: false, dismissedAll: true, currentStepIndex: 0 });
  },
}));
