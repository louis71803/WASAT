import { create } from "zustand";

interface AppStore {
  darkMode: boolean;
  activeConversationId: number | null;
  selectedCurrency: string;
  setDarkMode: (dark: boolean) => void;
  toggleDarkMode: () => void;
  setActiveConversationId: (id: number | null) => void;
  setSelectedCurrency: (currency: string) => void;
}

export const useAppStore = create<AppStore>((set) => ({
  darkMode: true,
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

  setActiveConversationId: (id) => set({ activeConversationId: id }),
  setSelectedCurrency: (currency) => set({ selectedCurrency: currency }),
}));
