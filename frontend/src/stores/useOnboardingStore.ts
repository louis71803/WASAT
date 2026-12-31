import { create } from "zustand";

const STORAGE_KEY = "wasat_onboarding_v1";
const ALL_TOUR_PAGES = ["dashboard", "settings", "agent", "timeline", "habits"] as const;

interface PersistedOnboarding {
  dismissedAll: boolean;
  completedPages: Record<string, boolean>;
}

function loadPersisted(): PersistedOnboarding {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return { dismissedAll: false, completedPages: {} };
    const parsed: unknown = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object") return { dismissedAll: false, completedPages: {} };
    const rec = parsed as Record<string, unknown>;
    const completedPages: Record<string, boolean> = {};
    if (rec.completedPages && typeof rec.completedPages === "object") {
      for (const [k, v] of Object.entries(rec.completedPages as Record<string, unknown>)) {
        if (typeof v === "boolean") completedPages[k] = v;
      }
    }
    return { dismissedAll: Boolean(rec.dismissedAll), completedPages };
  } catch {
    return { dismissedAll: false, completedPages: {} };
  }
}

function savePersisted(data: PersistedOnboarding): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(data));
  } catch {
    // ignore storage errors
  }
}

function areAllPagesCompleted(completedPages: Record<string, boolean>): boolean {
  return ALL_TOUR_PAGES.every((page) => Boolean(completedPages[page]));
}

interface OnboardingState {
  active: boolean;
  dismissedAll: boolean;
  completedPages: Record<string, boolean>;
  currentStepIndex: number;
  currentPageKey: string;
  initialEvaluated: boolean;
  evaluateInitialOnboarding: (providerCount: number) => void;
  syncPage: (pageKey: string) => void;
  startTour: (pageKey?: string) => void;
  nextStep: (totalSteps: number, pageKey: string) => void;
  prevStep: () => void;
  skipCurrentPage: (pageKey: string) => void;
  dismissAll: () => void;
}

const initial = loadPersisted();

export const useOnboardingStore = create<OnboardingState>((set, get) => ({
  active: false,
  dismissedAll: initial.dismissedAll,
  completedPages: initial.completedPages,
  currentStepIndex: 0,
  currentPageKey: "dashboard",
  initialEvaluated: false,

  evaluateInitialOnboarding: (providerCount) => {
    const state = get();
    if (state.initialEvaluated) return;
    const shouldActivate = !state.dismissedAll && providerCount === 0;
    set({
      initialEvaluated: true,
      active: shouldActivate ? true : state.active,
      currentStepIndex: shouldActivate ? 0 : state.currentStepIndex,
    });
  },

  syncPage: (pageKey) => {
    if (get().currentPageKey === pageKey) return;
    set({ currentPageKey: pageKey, currentStepIndex: 0 });
  },

  startTour: (pageKey) => {
    savePersisted({ dismissedAll: false, completedPages: {} });
    set((s) => ({
      active: true,
      dismissedAll: false,
      completedPages: {},
      currentStepIndex: 0,
      currentPageKey: pageKey ?? s.currentPageKey,
      initialEvaluated: true,
    }));
  },

  nextStep: (totalSteps, pageKey) => {
    const state = get();
    if (state.currentStepIndex + 1 < totalSteps) {
      set({ currentStepIndex: state.currentStepIndex + 1 });
      return;
    }
    const nextCompleted = { ...state.completedPages, [pageKey]: true };
    const allDone = areAllPagesCompleted(nextCompleted);
    savePersisted({ dismissedAll: allDone, completedPages: nextCompleted });
    set({ completedPages: nextCompleted, currentStepIndex: 0, dismissedAll: allDone, active: allDone ? false : state.active });
  },

  prevStep: () => set((s) => ({ currentStepIndex: Math.max(0, s.currentStepIndex - 1) })),

  skipCurrentPage: (pageKey) => {
    const state = get();
    const nextCompleted = { ...state.completedPages, [pageKey]: true };
    const allDone = areAllPagesCompleted(nextCompleted);
    savePersisted({ dismissedAll: allDone, completedPages: nextCompleted });
    set({ completedPages: nextCompleted, currentStepIndex: 0, dismissedAll: allDone, active: allDone ? false : state.active });
  },

  dismissAll: () => {
    savePersisted({ dismissedAll: true, completedPages: get().completedPages });
    set({ active: false, dismissedAll: true, currentStepIndex: 0 });
  },
}));
