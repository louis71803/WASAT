import { create } from "zustand";
import type { AppSettingsResponse } from "@/api/settings";

export type AppEnv = "development" | "production";

const THEME_STORAGE_KEY = "wasat_theme";

function readInitialDarkMode(): boolean {
  try {
    const saved = localStorage.getItem(THEME_STORAGE_KEY);
    if (saved === "dark") return true;
    if (saved === "light") return false;
  } catch {
    // ignore storage errors
  }
  return false;
}

function applyDarkClass(dark: boolean): void {
  if (typeof document !== "undefined") {
    document.documentElement.classList.toggle("dark", dark);
  }
  try {
    localStorage.setItem(THEME_STORAGE_KEY, dark ? "dark" : "light");
  } catch {
    // ignore storage errors
  }
}

const initialDarkMode = readInitialDarkMode();
if (typeof document !== "undefined") {
  document.documentElement.classList.toggle("dark", initialDarkMode);
}

interface AppStore {
  darkMode: boolean;
  appEnv: AppEnv;
  fireflyTarget: string;
  botName: string;
  featureHabitsEnabled: boolean;
  featureProactiveEnabled: boolean;
  featureReviewsEnabled: boolean;
  featureDiaryEnabled: boolean;
  chatBubbleSplitEnabled: boolean;
  activeConversationId: number | null;
  selectedCurrency: string;
  pendingChatDraft: string | null;
  setDarkMode: (dark: boolean) => void;
  toggleDarkMode: () => void;
  setAppEnv: (env: string, fireflyTarget?: string) => void;
  syncFeatureToggles: (settings: AppSettingsResponse) => void;
  setActiveConversationId: (id: number | null) => void;
  setSelectedCurrency: (currency: string) => void;
  setPendingChatDraft: (draft: string | null) => void;
}

export const useAppStore = create<AppStore>((set) => ({
  darkMode: initialDarkMode,
  appEnv: "development",
  fireflyTarget: "",
  botName: "生活助理",
  featureHabitsEnabled: true,
  featureProactiveEnabled: true,
  featureReviewsEnabled: true,
  featureDiaryEnabled: true,
  chatBubbleSplitEnabled: true,
  activeConversationId: null,
  selectedCurrency: "TWD",
  pendingChatDraft: null,

  setDarkMode: (dark) => {
    applyDarkClass(dark);
    set({ darkMode: dark });
  },

  toggleDarkMode: () =>
    set((state) => {
      const next = !state.darkMode;
      applyDarkClass(next);
      return { darkMode: next };
    }),

  setAppEnv: (env, fireflyTarget) =>
    set((prev) => ({
      appEnv: env === "production" ? "production" : "development",
      fireflyTarget: fireflyTarget !== undefined ? fireflyTarget : prev.fireflyTarget,
    })),

  syncFeatureToggles: (settings) =>
    set({
      botName: settings.bot_name?.trim() || "生活助理",
      featureHabitsEnabled: settings.feature_habits_enabled,
      featureProactiveEnabled: settings.feature_proactive_enabled,
      featureReviewsEnabled: settings.feature_reviews_enabled,
      featureDiaryEnabled: settings.feature_diary_enabled ?? true,
      chatBubbleSplitEnabled: settings.chat_bubble_split_enabled ?? true,
    }),

  setActiveConversationId: (id) => set({ activeConversationId: id }),
  setSelectedCurrency: (currency) => set({ selectedCurrency: currency }),
  setPendingChatDraft: (draft) => set({ pendingChatDraft: draft }),
}));
