import { create } from "zustand";
import {
  getExpressionLabel,
  getFxLabel,
  getMotionLabel,
  loadAvatarCatalog,
  type AvatarFxOverrides,
  type IkiAvatarPackSummary,
  type OuterParticleType,
} from "@/api/avatarAssets";
import { decisionApi, type AvatarCuePayload } from "@/api/decision";
import {
  getStableIkiVersion,
  readStoredIkiChannel,
  resetIkiRuntimeCache,
  saveStoredIkiChannel,
  type IkiRuntimeChannel,
} from "@/api/ikiRuntime";
import {
  HEAVY_POKE_CUES,
  LIGHT_POKE_CUES,
  resolveEffectivePerformance,
  type EffectivePerformance,
  type EffectivePerformanceInput,
  type IdleSleepStage,
  type PerformanceCue,
} from "@/stores/avatarPerformance";

export {
  resolveEffectivePerformance,
  type EffectivePerformance,
  type EffectivePerformanceInput,
  type IdleSleepStage,
  type PerformanceCue,
};

interface StoredPrefs {
  selectedPackId: string;
  eyeTrackingEnabled: boolean;
  chatStageExpanded: boolean;
}

interface AvatarStore {
  catalog: IkiAvatarPackSummary[];
  catalogLoaded: boolean;
  selectedPackId: string;
  activePack: IkiAvatarPackSummary | null;
  runtimeChannel: IkiRuntimeChannel;
  activeRuntimeChannel: IkiRuntimeChannel;
  runtimeVersionLabel: string;
  runtimeFallbackReason: string | null;
  eyeTrackingEnabled: boolean;
  chatStageExpanded: boolean;
  stageDockedAt: "sidebar" | "chat";
  activeExpression: string | null;
  activeLoop: string;
  motionQueue: { id: string; seq: number } | null;
  fxOverrides: AvatarFxOverrides;
  mouthOpenOverride: number;
  outerParticle: OuterParticleType;
  studioOverrideActive: boolean;
  cueActive: boolean;
  isUserTyping: boolean;
  isAgentThinking: boolean;
  idleStage: IdleSleepStage;
  initAvatarPacks: () => Promise<void>;
  selectPack: (packId: string) => void;
  setRuntimeChannel: (channel: IkiRuntimeChannel) => void;
  setRuntimeStatus: (s: { activeChannel: IkiRuntimeChannel; versionLabel: string; fallbackReason: string | null }) => void;
  setEyeTrackingEnabled: (enabled: boolean) => void;
  setChatStageExpanded: (expanded: boolean) => void;
  setStageDockedAt: (target: "sidebar" | "chat") => void;
  setUserTyping: (typing: boolean) => void;
  setAgentThinking: (thinking: boolean) => void;
  setIdleStage: (stage: IdleSleepStage) => void;
  setStudioExpression: (expression: string | null) => void;
  setStudioLoop: (loop: string) => void;
  triggerMotion: (motionId: string) => void;
  setFxOverride: (paramId: string, value: number) => void;
  setMouthOpenOverride: (value: number) => void;
  resetStudioOverrides: () => void;
  applyPerformanceCue: (cue: PerformanceCue) => void;
  applyServerAvatarCue: (cue: AvatarCuePayload) => void;
  triggerCelebration: () => void;
  pokeAvatar: () => void;
}

function syncPackCapabilities(pack: IkiAvatarPackSummary | null): void {
  if (!pack) return;
  const semExpr = pack.customSemantics?.expressions ?? {};
  void decisionApi
    .syncAvatarCapabilities({
      pack_id: pack.id,
      pack_name: pack.name,
      expressions: pack.expressions.map((id) => ({
        id,
        label: getExpressionLabel(id, pack),
        cue: semExpr[id]?.prompt?.trim() ?? "",
      })),
      motions: pack.motions.map((id) => ({ id, label: getMotionLabel(id, pack), cue: "" })),
      loops: pack.loops,
      fx_params: pack.fxParams.map((id) => ({ id, label: getFxLabel(id, pack), cue: "" })),
      outer_particles: ["none", "zzz", "music", "sparkle", "heart"],
    })
    .catch(() => undefined);
}

const PREFS_KEY = "wasat_avatar_prefs_v2";
let cueTimer: number | null = null;
let motionSeq = 0;
let pokeTimestamps: number[] = [];
let lightPokeIdx = 0;
let heavyPokeIdx = 0;

function readPrefs(): StoredPrefs {
  const def: StoredPrefs = { selectedPackId: "auto", eyeTrackingEnabled: true, chatStageExpanded: true };
  try {
    const raw = localStorage.getItem(PREFS_KEY);
    if (!raw) return def;
    const obj = JSON.parse(raw) as Record<string, unknown>;
    return {
      selectedPackId: typeof obj.selectedPackId === "string" ? obj.selectedPackId : "auto",
      eyeTrackingEnabled: typeof obj.eyeTrackingEnabled === "boolean" ? obj.eyeTrackingEnabled : true,
      chatStageExpanded: typeof obj.chatStageExpanded === "boolean" ? obj.chatStageExpanded : true,
    };
  } catch {
    return def;
  }
}

const savePrefs = (prefs: StoredPrefs): void => {
  try { localStorage.setItem(PREFS_KEY, JSON.stringify(prefs)); } catch { /* ignore */ }
};

function pickPack(catalog: IkiAvatarPackSummary[], id: string): { pack: IkiAvatarPackSummary | null; resolvedId: string } {
  if (id === "none") return { pack: null, resolvedId: "none" };
  if (id === "auto") return { pack: catalog[0] ?? null, resolvedId: "auto" };
  const exact = catalog.find((p) => p.id === id);
  return exact ? { pack: exact, resolvedId: id } : { pack: catalog[0] ?? null, resolvedId: "auto" };
}

const initPrefs = readPrefs();

export const useAvatarStore = create<AvatarStore>((set, get) => ({
  catalog: [],
  catalogLoaded: false,
  selectedPackId: initPrefs.selectedPackId,
  activePack: null,
  runtimeChannel: readStoredIkiChannel(),
  activeRuntimeChannel: "stable",
  runtimeVersionLabel: `v${getStableIkiVersion()} (穩定版)`,
  runtimeFallbackReason: null,
  eyeTrackingEnabled: initPrefs.eyeTrackingEnabled,
  chatStageExpanded: initPrefs.chatStageExpanded,
  stageDockedAt: "sidebar",
  activeExpression: null,
  activeLoop: "Idle",
  motionQueue: null,
  fxOverrides: {},
  mouthOpenOverride: 0,
  outerParticle: "none",
  studioOverrideActive: false,
  cueActive: false,
  isUserTyping: false,
  isAgentThinking: false,
  idleStage: "awake",

  initAvatarPacks: async () => {
    const doc = await loadAvatarCatalog();
    const { selectedPackId, eyeTrackingEnabled, chatStageExpanded } = get();
    const { pack, resolvedId } = pickPack(doc.packs, selectedPackId);
    if (resolvedId !== selectedPackId) savePrefs({ selectedPackId: resolvedId, eyeTrackingEnabled, chatStageExpanded });
    set({ catalog: doc.packs, catalogLoaded: true, selectedPackId: resolvedId, activePack: pack });
    syncPackCapabilities(pack);
  },

  selectPack: (packId) => {
    const { catalog, eyeTrackingEnabled, chatStageExpanded } = get();
    const { pack, resolvedId } = pickPack(catalog, packId);
    savePrefs({ selectedPackId: resolvedId, eyeTrackingEnabled, chatStageExpanded });
    set({ selectedPackId: resolvedId, activePack: pack, studioOverrideActive: false, activeExpression: null, activeLoop: "Idle", fxOverrides: {}, mouthOpenOverride: 0, outerParticle: "none" });
    syncPackCapabilities(pack);
  },

  setRuntimeChannel: (channel) => {
    saveStoredIkiChannel(channel);
    resetIkiRuntimeCache();
    set({ runtimeChannel: channel, runtimeFallbackReason: null });
  },

  setRuntimeStatus: ({ activeChannel, versionLabel, fallbackReason }) =>
    set({ activeRuntimeChannel: activeChannel, runtimeVersionLabel: versionLabel, runtimeFallbackReason: fallbackReason }),

  setEyeTrackingEnabled: (enabled) => {
    const { selectedPackId, chatStageExpanded } = get();
    savePrefs({ selectedPackId, eyeTrackingEnabled: enabled, chatStageExpanded });
    set({ eyeTrackingEnabled: enabled });
  },

  setChatStageExpanded: (expanded) => {
    const { selectedPackId, eyeTrackingEnabled } = get();
    savePrefs({ selectedPackId, eyeTrackingEnabled, chatStageExpanded: expanded });
    set({ chatStageExpanded: expanded });
  },

  setStageDockedAt: (target) => { if (get().stageDockedAt !== target) set({ stageDockedAt: target }); },
  setUserTyping: (typing) => { if (get().isUserTyping !== typing) set({ isUserTyping: typing }); },
  setAgentThinking: (thinking) => { if (get().isAgentThinking !== thinking) set({ isAgentThinking: thinking }); },
  setIdleStage: (stage) => { if (get().idleStage !== stage) set({ idleStage: stage }); },

  setStudioExpression: (expression) => {
    if (cueTimer !== null) { window.clearTimeout(cueTimer); cueTimer = null; }
    set({ activeExpression: expression, studioOverrideActive: true, cueActive: false });
  },
  setStudioLoop: (loop) => set({ activeLoop: loop, studioOverrideActive: true }),
  triggerMotion: (motionId) => set({ motionQueue: { id: motionId, seq: ++motionSeq } }),
  setFxOverride: (paramId, value) =>
    set((prev) => ({ fxOverrides: { ...prev.fxOverrides, [paramId]: Math.max(0, Math.min(1, value)) } })),
  setMouthOpenOverride: (value) => set({ mouthOpenOverride: Math.max(0, Math.min(1, value)) }),
  resetStudioOverrides: () => {
    if (cueTimer !== null) { window.clearTimeout(cueTimer); cueTimer = null; }
    set({ studioOverrideActive: false, cueActive: false, activeExpression: null, activeLoop: "Idle", fxOverrides: {}, mouthOpenOverride: 0, outerParticle: "none" });
  },

  applyPerformanceCue: (cue) => {
    if (cueTimer !== null) { window.clearTimeout(cueTimer); cueTimer = null; }
    const holdMs = cue.holdMs ?? 4000;
    set((prev) => ({
      studioOverrideActive: false,
      cueActive: holdMs > 0,
      activeExpression: cue.expression !== undefined ? cue.expression : prev.activeExpression,
      activeLoop: cue.loop ?? prev.activeLoop,
      motionQueue: cue.motion ? { id: cue.motion, seq: ++motionSeq } : prev.motionQueue,
      fxOverrides: cue.fx ? { ...cue.fx } : prev.fxOverrides,
      outerParticle: cue.outerParticle ?? "none",
    }));
    if (holdMs > 0) {
      cueTimer = window.setTimeout(() => {
        cueTimer = null;
        set({ cueActive: false, activeExpression: null, activeLoop: "Idle", fxOverrides: {}, outerParticle: "none" });
      }, holdMs);
    }
  },

  applyServerAvatarCue: (cue) =>
    get().applyPerformanceCue({
      expression: cue.expression ?? null,
      motion: cue.motion ?? undefined,
      loop: cue.loop ?? undefined,
      fx: cue.fx ?? {},
      outerParticle: cue.outer_particle ?? "none",
      holdMs: cue.hold_ms || 4500,
    }),

  triggerCelebration: () =>
    get().applyPerformanceCue({ expression: "laugh", motion: "Bounce", outerParticle: "sparkle", holdMs: 4000 }),

  pokeAvatar: () => {
    const now = Date.now();
    pokeTimestamps = pokeTimestamps.filter((ts) => now - ts <= 3000);
    pokeTimestamps.push(now);
    if (pokeTimestamps.length >= 6) {
      pokeTimestamps = [];
      get().applyPerformanceCue(HEAVY_POKE_CUES[heavyPokeIdx++ % HEAVY_POKE_CUES.length]);
    } else if (pokeTimestamps.length >= 4) {
      get().applyPerformanceCue({ expression: "surprised", motion: "Flinch", holdMs: 3200 });
    } else {
      get().applyPerformanceCue(LIGHT_POKE_CUES[lightPokeIdx++ % LIGHT_POKE_CUES.length]);
    }
  },
}));
