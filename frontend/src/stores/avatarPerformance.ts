import type { AvatarFxOverrides, OuterParticleType } from "@/api/avatarAssets";
import type { BreakCompanionPayload, CubicState } from "@/api/cubicWs";

export type IdleSleepStage = "awake" | "sleepy" | "sleepy_yawn" | "sleepy_doze";

export interface PerformanceCue {
  expression?: string | null;
  motion?: string;
  loop?: string;
  fx?: AvatarFxOverrides;
  outerParticle?: OuterParticleType;
  holdMs?: number;
}

export interface EffectivePerformanceInput {
  studioOverrideActive: boolean;
  cueActive: boolean;
  activeExpression: string | null;
  activeLoop: string;
  outerParticle: OuterParticleType;
  isUserTyping: boolean;
  isAgentThinking: boolean;
  idleStage: IdleSleepStage;
  cubicState: CubicState;
  pomodoroStatus: string;
  breakAction: BreakCompanionPayload["avatar_action"];
  now?: Date;
}

export interface EffectivePerformance {
  expression: string | null;
  loop: string;
  outerParticle: OuterParticleType;
}

export const LIGHT_POKE_CUES: readonly PerformanceCue[] = [
  { expression: "shy", motion: "Giggle", outerParticle: "heart", holdMs: 3200 },
  { expression: "playful", motion: "Wink", outerParticle: "none", holdMs: 3000 },
  { expression: "tsundere", motion: "TurnAway", outerParticle: "none", holdMs: 3200 },
];

export const HEAVY_POKE_CUES: readonly PerformanceCue[] = [
  { expression: "disgusted", motion: "Shake", outerParticle: "none", holdMs: 4000 },
  { expression: "panic", motion: "Flinch", outerParticle: "none", holdMs: 4000 },
];

export function resolveEffectivePerformance(i: EffectivePerformanceInput): EffectivePerformance {
  if (i.studioOverrideActive || i.cueActive) {
    return { expression: i.activeExpression, loop: i.activeLoop, outerParticle: i.outerParticle };
  }
  if (i.cubicState === "BREAK_COMPANION") {
    const upbeat = i.breakAction === "drink_water" || i.breakAction === "stretch";
    return { expression: upbeat ? "smile" : "relieved", loop: "Swaying", outerParticle: "music" };
  }
  if (i.isAgentThinking) return { expression: null, loop: "Thinking", outerParticle: "none" };
  if (i.isUserTyping) return { expression: "smile", loop: "Listening", outerParticle: "none" };
  if (i.cubicState === "POMODORO" && i.pomodoroStatus === "running") {
    return { expression: null, loop: "Idle", outerParticle: "none" };
  }
  if (i.cubicState === "FINANCE_POPUP") return { expression: "laugh", loop: "Idle", outerParticle: "sparkle" };
  if (i.cubicState === "AGENT_NOTIFY") return { expression: "smile", loop: "Idle", outerParticle: "none" };
  const now = i.now ?? new Date();
  const mins = now.getHours() * 60 + now.getMinutes();
  if (i.idleStage === "sleepy_yawn" || i.idleStage === "sleepy_doze" || mins >= 1410 || mins < 330) {
    return { expression: "relieved", loop: "Idle", outerParticle: "zzz" };
  }
  return { expression: null, loop: "Idle", outerParticle: "none" };
}
