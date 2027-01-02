import { create } from "zustand";
import {
  loadAvatarCatalog,
  type AvatarFxOverrides,
  type IkiAvatarPackSummary,
  type OuterParticleType,
} from "@/api/avatarAssets";
import type { AvatarCuePayload } from "@/api/decision";
import { sendAvatarMoodPingDebounced } from "@/api/livingCompanion";
import {
  getStableIkiVersion,
  readStoredIkiChannel,
  resetIkiRuntimeCache,
  saveStoredIkiChannel,
  type IkiRuntimeChannel,
} from "@/api/ikiRuntime";
import {
  buildLifeEventCue,
  pickAvatarPack,
  readAvatarPrefs,
  saveAvatarPrefs,
  syncPackCapabilitiesToServer,
  type LifeEventMeta,
  type LifeEventType,
} from "@/stores/avatarLifeEvents";
import {
  normalizeCueForPack,
  pickPokeCue,
  resolveEffectivePerformance,
  type EffectivePerformance,
  type EffectivePerformanceInput,
  type IdleSleepStage,
  type PerformanceCue,
} from "@/stores/avatarPerformance";
import { useMascotStore } from "@/stores/useMascotStore";

export {
  resolveEffectivePerformance,
  type EffectivePerformance,
  type EffectivePerformanceInput,
  type IdleSleepStage,
  type LifeEventMeta,
  type LifeEventType,
  type PerformanceCue,
};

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
  triggerLifeEvent: (eventType: LifeEventType, meta?: LifeEventMeta) => void;
  pokeAvatar: () => void;
}

let cueTimer: number | null = null;
let motionSeq = 0;
let pokeTimestamps: number[] = [];
const initPrefs = readAvatarPrefs();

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
    const { pack, resolvedId } = pickAvatarPack(doc.packs, selectedPackId);
    if (resolvedId !== selectedPackId) saveAvatarPrefs({ selectedPackId: resolvedId, eyeTrackingEnabled, chatStageExpanded });
    set({ catalog: doc.packs, catalogLoaded: true, selectedPackId: resolvedId, activePack: pack });
    syncPackCapabilitiesToServer(pack);
  },

  selectPack: (packId) => {
    const { catalog, eyeTrackingEnabled, chatStageExpanded } = get();
    const { pack, resolvedId } = pickAvatarPack(catalog, packId);
    saveAvatarPrefs({ selectedPackId: resolvedId, eyeTrackingEnabled, chatStageExpanded });
    set({
      selectedPackId: resolvedId, activePack: pack, studioOverrideActive: false, cueActive: false,
      activeExpression: null, activeLoop: "Idle", fxOverrides: {}, mouthOpenOverride: 0, outerParticle: "none",
    });
    syncPackCapabilitiesToServer(pack);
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
    saveAvatarPrefs({ selectedPackId, eyeTrackingEnabled: enabled, chatStageExpanded });
    set({ eyeTrackingEnabled: enabled });
  },

  setChatStageExpanded: (expanded) => {
    const { selectedPackId, eyeTrackingEnabled } = get();
    saveAvatarPrefs({ selectedPackId, eyeTrackingEnabled, chatStageExpanded: expanded });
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
    set({
      studioOverrideActive: false, cueActive: false, activeExpression: null,
      activeLoop: "Idle", fxOverrides: {}, mouthOpenOverride: 0, outerParticle: "none",
    });
  },

  applyPerformanceCue: (rawCue) => {
    if (cueTimer !== null) { window.clearTimeout(cueTimer); cueTimer = null; }
    const cue = normalizeCueForPack(rawCue, get().activePack);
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
      expression: cue.expression ?? null, motion: cue.motion ?? undefined, loop: cue.loop ?? undefined,
      fx: cue.fx ?? {}, outerParticle: cue.outer_particle ?? "none", holdMs: cue.hold_ms || 4500,
    }),

  triggerCelebration: () => get().triggerLifeEvent("expense"),

  triggerLifeEvent: (eventType, meta) => {
    get().applyPerformanceCue(buildLifeEventCue(eventType, meta, get().activePack));
    if (eventType === "expense" || eventType === "habit" || eventType === "goal") {
      useMascotStore.getState().triggerMascotCelebrate();
    }
  },

  pokeAvatar: () => {
    const now = Date.now();
    pokeTimestamps = pokeTimestamps.filter((ts) => now - ts <= 3000);
    pokeTimestamps.push(now);
    const count = pokeTimestamps.length;
    if (count >= 6) pokeTimestamps = [];
    get().applyPerformanceCue(pickPokeCue(count, get().activePack));
    sendAvatarMoodPingDebounced(count >= 6 ? 3 : count >= 4 ? 2 : 1, get().activeExpression);
  },
}));
