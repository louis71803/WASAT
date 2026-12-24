import { create } from "zustand";
import {
  loadAvatarCatalog,
  loadAvatarPackManifest,
  preloadAvatarPack,
  type AvatarManifest,
  type AvatarPackSummary,
} from "@/api/avatarAssets";
import type { BreakCompanionPayload, CubicState } from "@/api/cubicWs";

export type IdleSleepStage = "awake" | "sleepy" | "sleepy_yawn" | "sleepy_doze";

interface StoredPrefs {
  selectedPackId: string;
  eyeTrackingEnabled: boolean;
  blinkEnabled: boolean;
}

export interface EffectiveMoodInput {
  manualPreviewMood: string | null;
  isAgentThinking: boolean;
  thinkingVariant: "thinking_chin" | "thinking";
  transientMood: string | null;
  idleStage: IdleSleepStage;
  cubicState: CubicState;
  pomodoroStatus: string;
  breakAction: BreakCompanionPayload["avatar_action"];
  notifyMood: string;
  now?: Date;
}

interface AvatarStore {
  catalog: AvatarPackSummary[];
  catalogLoaded: boolean;
  selectedPackId: string;
  activePack: AvatarPackSummary | null;
  activeManifest: AvatarManifest | null;
  eyeTrackingEnabled: boolean;
  blinkEnabled: boolean;
  manualPreviewMood: string | null;
  isAgentThinking: boolean;
  thinkingVariant: "thinking_chin" | "thinking";
  transientMood: string | null;
  idleStage: IdleSleepStage;
  initAvatarPacks: () => Promise<void>;
  selectPack: (packId: string) => Promise<void>;
  setEyeTrackingEnabled: (enabled: boolean) => void;
  setBlinkEnabled: (enabled: boolean) => void;
  setManualPreviewMood: (mood: string | null) => void;
  setAgentThinking: (thinking: boolean) => void;
  triggerTransientMood: (mood: string, durationMs?: number) => void;
  recordPoke: () => void;
  setIdleStage: (stage: IdleSleepStage) => void;
}

const PREFS_KEY = "wasat_avatar_prefs_v1";
const LIGHT_POKE_MOODS = ["happy_smile", "playful", "shy"] as const;
const BREAK_MOOD_MAP: Record<BreakCompanionPayload["avatar_action"], string> = {
  drink_water: "break_water",
  look_far: "break_look_far",
  stretch: "break_stretch",
  breathe: "break_breathe",
};

let transientTimer: number | null = null;
let pokeTimestamps: number[] = [];
let lightPokeIdx = 0;

function readPrefs(): StoredPrefs {
  const d: StoredPrefs = { selectedPackId: "auto", eyeTrackingEnabled: true, blinkEnabled: true };
  try {
    const raw = localStorage.getItem(PREFS_KEY);
    if (!raw) return d;
    const obj = JSON.parse(raw) as Record<string, unknown>;
    return {
      selectedPackId: typeof obj.selectedPackId === "string" ? obj.selectedPackId : "auto",
      eyeTrackingEnabled: typeof obj.eyeTrackingEnabled === "boolean" ? obj.eyeTrackingEnabled : true,
      blinkEnabled: typeof obj.blinkEnabled === "boolean" ? obj.blinkEnabled : true,
    };
  } catch {
    return d;
  }
}

function savePrefs(prefs: StoredPrefs): void {
  try {
    localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
  } catch {
    // ignore storage errors
  }
}

function pickPack(catalog: AvatarPackSummary[], id: string): { pack: AvatarPackSummary | null; resolvedId: string } {
  if (id === "none") return { pack: null, resolvedId: "none" };
  if (id === "auto") return { pack: catalog[0] ?? null, resolvedId: "auto" };
  const exact = catalog.find((p) => p.id === id);
  return exact ? { pack: exact, resolvedId: id } : { pack: catalog[0] ?? null, resolvedId: "auto" };
}

export function resolveEffectiveMood(i: EffectiveMoodInput): string {
  if (i.manualPreviewMood) return i.manualPreviewMood;
  if (i.cubicState === "BREAK_COMPANION") return BREAK_MOOD_MAP[i.breakAction] ?? "caring";
  if (i.isAgentThinking) return i.thinkingVariant;
  if (i.transientMood) return i.transientMood;
  if (i.cubicState === "POMODORO" && i.pomodoroStatus === "running") return "focused";
  if (i.cubicState === "AGENT_NOTIFY") return i.notifyMood.trim() || "caring";
  if (i.cubicState === "FINANCE_POPUP") return "happy_smile";
  if (i.idleStage !== "awake") return i.idleStage;
  const now = i.now ?? new Date();
  const mins = now.getHours() * 60 + now.getMinutes();
  return mins >= 23 * 60 + 30 || mins < 5 * 60 + 30 ? "sleepy" : "default";
}

const init = readPrefs();

export const useAvatarStore = create<AvatarStore>((set, get) => ({
  catalog: [],
  catalogLoaded: false,
  selectedPackId: init.selectedPackId,
  activePack: null,
  activeManifest: null,
  eyeTrackingEnabled: init.eyeTrackingEnabled,
  blinkEnabled: init.blinkEnabled,
  manualPreviewMood: null,
  isAgentThinking: false,
  thinkingVariant: "thinking_chin",
  transientMood: null,
  idleStage: "awake",

  initAvatarPacks: async () => {
    const doc = await loadAvatarCatalog();
    const { selectedPackId, eyeTrackingEnabled, blinkEnabled } = get();
    const { pack, resolvedId } = pickPack(doc.packs, selectedPackId);
    if (resolvedId !== selectedPackId) savePrefs({ selectedPackId: resolvedId, eyeTrackingEnabled, blinkEnabled });
    if (!pack) {
      set({ catalog: doc.packs, catalogLoaded: true, selectedPackId: resolvedId, activePack: null, activeManifest: null });
      return;
    }
    const manifest = await loadAvatarPackManifest(pack);
    if (manifest) preloadAvatarPack(manifest, pack.baseUrl);
    set({ catalog: doc.packs, catalogLoaded: true, selectedPackId: resolvedId, activePack: manifest ? pack : null, activeManifest: manifest });
  },

  selectPack: async (packId) => {
    const { catalog, eyeTrackingEnabled, blinkEnabled } = get();
    const { pack, resolvedId } = pickPack(catalog, packId);
    savePrefs({ selectedPackId: resolvedId, eyeTrackingEnabled, blinkEnabled });
    set({ selectedPackId: resolvedId, manualPreviewMood: null });
    if (!pack) {
      set({ activePack: null, activeManifest: null });
      return;
    }
    const manifest = await loadAvatarPackManifest(pack);
    if (manifest) preloadAvatarPack(manifest, pack.baseUrl);
    set({ activePack: manifest ? pack : null, activeManifest: manifest });
  },

  setEyeTrackingEnabled: (enabled) => {
    const { selectedPackId, blinkEnabled } = get();
    savePrefs({ selectedPackId, eyeTrackingEnabled: enabled, blinkEnabled });
    set({ eyeTrackingEnabled: enabled });
  },

  setBlinkEnabled: (enabled) => {
    const { selectedPackId, eyeTrackingEnabled } = get();
    savePrefs({ selectedPackId, eyeTrackingEnabled, blinkEnabled: enabled });
    set({ blinkEnabled: enabled });
  },

  setManualPreviewMood: (mood) => set({ manualPreviewMood: mood }),

  setAgentThinking: (thinking) =>
    set((prev) => ({
      isAgentThinking: thinking,
      thinkingVariant:
        thinking && !prev.isAgentThinking
          ? prev.thinkingVariant === "thinking_chin" ? "thinking" : "thinking_chin"
          : prev.thinkingVariant,
    })),

  triggerTransientMood: (mood, durationMs = 3200) => {
    if (transientTimer !== null) window.clearTimeout(transientTimer);
    set({ transientMood: mood });
    transientTimer = window.setTimeout(() => {
      transientTimer = null;
      set({ transientMood: null });
    }, durationMs);
  },

  recordPoke: () => {
    const now = Date.now();
    pokeTimestamps = pokeTimestamps.filter((ts) => now - ts <= 3000);
    pokeTimestamps.push(now);
    if (pokeTimestamps.length >= 6) {
      pokeTimestamps = [];
      get().triggerTransientMood("disgusted", 4000);
      return;
    }
    if (pokeTimestamps.length >= 4) {
      get().triggerTransientMood("surprised", 3000);
      return;
    }
    get().triggerTransientMood(LIGHT_POKE_MOODS[lightPokeIdx++ % LIGHT_POKE_MOODS.length], 2800);
  },

  setIdleStage: (stage) => {
    if (get().idleStage !== stage) set({ idleStage: stage });
  },
}));
