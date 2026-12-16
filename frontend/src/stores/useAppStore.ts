import { create } from "zustand";
import type { AppSettingsResponse } from "@/api/settings";

export type AppEnv = "development" | "production";

interface AppStore {
  darkMode: boolean;
  appEnv: AppEnv;
  featureHabitsEnabled: boolean;
  featureProactiveEnabled: boolean;
  featureReviewsEnabled: boolean;
  featureDiaryEnabled: boolean;
  chatBubbleSplitEnabled: boolean;
  activeConversationId: number | null;
  selectedCurrency: string;
  setDarkMode: (dark: boolean) => void;
  toggleDarkMode: () => void;
  setAppEnv: (env: string) => void;
  syncFeatureToggles: (settings: AppSettingsResponse) => void;
  setActiveConversationId: (id: number | null) => void;
  setSelectedCurrency: (currency: string) => void;
}

export const useAppStore = create<AppStore>((set) => ({
  darkMode: true,
  appEnv: "development",
  featureHabitsEnabled: true,
  featureProactiveEnabled: true,
  featureReviewsEnabled: true,
  featureDiaryEnabled: true,
  chatBubbleSplitEnabled: true,
  activeConversationId: null,
  selectedCurrency: "TWD",

  setDarkMode: (dark) => {
    if (dark) {
      document.documentElement.classList.add("dark");
    } else {
      document.documentElement.classList.remove("dark");
    }
    set({ darkMode: dark });
  },

  toggleDarkMode: () =>
    set((state) => {
      const next = !state.darkMode;
      if (next) {
        document.documentElement.classList.add("dark");
      } else {
        document.documentElement.classList.remove("dark");
      }
      return { darkMode: next };
    }),

  setAppEnv: (env) =>
    set({
      appEnv: env === "production" ? "production" : "development",
    }),

  syncFeatureToggles: (settings) =>
    set({
      featureHabitsEnabled: settings.feature_habits_enabled,
      featureProactiveEnabled: settings.feature_proactive_enabled,
      featureReviewsEnabled: settings.feature_reviews_enabled,
      featureDiaryEnabled: settings.feature_diary_enabled ?? true,
      chatBubbleSplitEnabled: settings.chat_bubble_split_enabled ?? true,
    }),

  setActiveConversationId: (id) => set({ activeConversationId: id }),
  setSelectedCurrency: (currency) => set({ selectedCurrency: currency }),
}));
