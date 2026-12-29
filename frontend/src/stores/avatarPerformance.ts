import {
  findCaseInsensitiveEntry,
  type AvatarFxOverrides,
  type IkiAvatarPackSummary,
  type OuterParticleType,
} from "@/api/avatarAssets";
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
  { expression: "wink", motion: "Tilt", outerParticle: "none", holdMs: 3000 },
  { expression: "tsundere", motion: "TurnAway", outerParticle: "none", holdMs: 3200 },
];
export const MEDIUM_POKE_CUES: readonly PerformanceCue[] = [
  { expression: "surprised", motion: "Flinch", outerParticle: "none", holdMs: 3200 },
];
export const HEAVY_POKE_CUES: readonly PerformanceCue[] = [
  { expression: "disgusted", motion: "Shake", outerParticle: "none", holdMs: 4000 },
  { expression: "panic", motion: "Flinch", outerParticle: "none", holdMs: 4000 },
];

let lastWinkExpressionId: string | null = null;
let lightPokeIdx = 0;
let mediumPokeIdx = 0;
let heavyPokeIdx = 0;

function pickAlternatingWink(pack: IkiAvatarPackSummary, requestedExpr: string): string {
  const exprMap = new Map(pack.expressions.map((e) => [e.toLowerCase(), e]));
  const rawAlts = pack.customSemantics?.winkAlternates?.length ? pack.customSemantics.winkAlternates : ["wink", "wink_L"];
  const validAlts = rawAlts.map((id) => exprMap.get(id.toLowerCase())).filter((id): id is string => Boolean(id));
  if (validAlts.length < 2) return exprMap.get(requestedExpr.toLowerCase()) ?? requestedExpr;
  const pool = validAlts.filter((id) => id.toLowerCase() !== (lastWinkExpressionId ?? "").toLowerCase());
  const candidates = pool.length > 0 ? pool : validAlts;
  const chosen = candidates[Math.floor(Math.random() * candidates.length)];
  lastWinkExpressionId = chosen;
  return chosen;
}

export function normalizeCueForPack(cue: PerformanceCue, pack: IkiAvatarPackSummary | null): PerformanceCue {
  if (!pack) return cue;
  const disabledMotions = new Set((pack.customSemantics?.disabledMotions ?? []).map((m) => m.trim().toLowerCase()));
  const motionMap = new Map(pack.motions.map((m) => [m.toLowerCase(), m]));
  let { expression: expr, motion, loop, outerParticle } = cue;

  if (motion && disabledMotions.has(motion.trim().toLowerCase())) {
    if (motion.trim().toLowerCase() === "wink" && !expr) expr = "wink";
    motion = motionMap.get("tilt");
  }
  if (expr) {
    const lowerExpr = expr.trim().toLowerCase();
    const winkSet = new Set(
      (pack.customSemantics?.winkAlternates?.length ? pack.customSemantics.winkAlternates : ["wink", "wink_L"]).map((w) => w.toLowerCase())
    );
    if (lowerExpr === "wink" || winkSet.has(lowerExpr)) {
      expr = pickAlternatingWink(pack, expr);
      if (!motion) motion = motionMap.get("tilt");
    }
    const meta = findCaseInsensitiveEntry(pack.customSemantics?.expressions, expr);
    if (meta) {
      if (!motion && meta.defaultMotion && !disabledMotions.has(meta.defaultMotion.trim().toLowerCase())) {
        motion = motionMap.get(meta.defaultMotion.trim().toLowerCase()) ?? meta.defaultMotion;
      }
      if (!loop && meta.defaultLoop) loop = meta.defaultLoop;
      if (outerParticle === undefined && meta.outerParticle) outerParticle = meta.outerParticle;
    }
  }
  return { ...cue, expression: expr, motion, loop, outerParticle };
}

export function pickPokeCue(pokeCount: number, pack: IkiAvatarPackSummary | null): PerformanceCue {
  const ladder = pack?.customSemantics?.pokeLadder;
  if (pokeCount >= 6) {
    const list = ladder?.heavy?.length ? ladder.heavy : HEAVY_POKE_CUES;
    return list[heavyPokeIdx++ % list.length];
  }
  if (pokeCount >= 4) {
    const list = ladder?.medium?.length ? ladder.medium : MEDIUM_POKE_CUES;
    return list[mediumPokeIdx++ % list.length];
  }
  const list = ladder?.light?.length ? ladder.light : LIGHT_POKE_CUES;
  return list[lightPokeIdx++ % list.length];
}

export function resolveEffectivePerformance(i: EffectivePerformanceInput): EffectivePerformance {
  if (i.studioOverrideActive || i.cueActive) {
    return { expression: i.activeExpression, loop: i.activeLoop, outerParticle: i.outerParticle };
  }
  if (i.cubicState === "BREAK_COMPANION") return { expression: "relieved", loop: "Swaying", outerParticle: "music" };
  if (i.isAgentThinking) return { expression: null, loop: "Thinking", outerParticle: "none" };
  if (i.isUserTyping) return { expression: null, loop: "Listening", outerParticle: "none" };
  if (i.cubicState === "POMODORO" && i.pomodoroStatus === "running") return { expression: null, loop: "Idle", outerParticle: "none" };
  if (i.cubicState === "FINANCE_POPUP") return { expression: "laugh", loop: "Idle", outerParticle: "sparkle" };
  if (i.cubicState === "AGENT_NOTIFY") return { expression: null, loop: "Idle", outerParticle: "none" };
  const now = i.now ?? new Date();
  const mins = now.getHours() * 60 + now.getMinutes();
  if (i.idleStage === "sleepy_yawn" || i.idleStage === "sleepy_doze" || mins >= 1410 || mins < 330) {
    return { expression: "relieved", loop: "Idle", outerParticle: "zzz" };
  }
  return { expression: null, loop: "Idle", outerParticle: "none" };
}
