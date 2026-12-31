import { create } from "zustand";

export type MascotColorMode = "auto" | "warm" | "castor" | "pollux";
export type MascotPaletteKey = "warm" | "castor" | "pollux";

const ENABLED_KEY = "wasat_mascot_enabled";
const COLOR_MODE_KEY = "wasat_mascot_color_mode";

function readInitialEnabled(): boolean {
  try {
    const raw = localStorage.getItem(ENABLED_KEY);
    if (raw === "false" || raw === "0") return false;
    if (raw === "true" || raw === "1") return true;
  } catch {
    // ignore storage failures
  }
  return true;
}

function readInitialColorMode(): MascotColorMode {
  try {
    const raw = localStorage.getItem(COLOR_MODE_KEY);
    if (raw === "auto" || raw === "warm" || raw === "castor" || raw === "pollux") {
      return raw;
    }
  } catch {
    // ignore storage failures
  }
  return "auto";
}

export function resolveMascotPaletteKey(
  colorMode: MascotColorMode,
  activeAvatarPackId?: string | null,
  fallbackHint?: string | null
): MascotPaletteKey {
  if (colorMode !== "auto") return colorMode;
  const probe = `${activeAvatarPackId ?? ""} ${fallbackHint ?? ""}`.toLowerCase();
  if (probe.includes("castor")) return "castor";
  if (probe.includes("pollux")) return "pollux";
  return "warm";
}

interface MascotStore {
  enabled: boolean;
  colorMode: MascotColorMode;
  celebrationSeq: number;
  setEnabled: (enabled: boolean) => void;
  toggleEnabled: () => void;
  setColorMode: (mode: MascotColorMode) => void;
  triggerMascotCelebrate: () => void;
}

export const useMascotStore = create<MascotStore>((set) => ({
  enabled: readInitialEnabled(),
  colorMode: readInitialColorMode(),
  celebrationSeq: 0,

  setEnabled: (enabled) => {
    try {
      localStorage.setItem(ENABLED_KEY, enabled ? "true" : "false");
    } catch {
      // ignore storage failures
    }
    set({ enabled });
  },

  toggleEnabled: () =>
    set((prev) => {
      const next = !prev.enabled;
      try {
        localStorage.setItem(ENABLED_KEY, next ? "true" : "false");
      } catch {
        // ignore storage failures
      }
      return { enabled: next };
    }),

  setColorMode: (colorMode) => {
    try {
      localStorage.setItem(COLOR_MODE_KEY, colorMode);
    } catch {
      // ignore storage failures
    }
    set({ colorMode });
  },

  triggerMascotCelebrate: () =>
    set((prev) => ({ celebrationSeq: prev.celebrationSeq + 1 })),
}));
