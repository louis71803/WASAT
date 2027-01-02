import {
  findCaseInsensitiveEntry,
  getExpressionLabel,
  getFxLabel,
  getMotionLabel,
  readSemanticCue,
  type IkiAvatarPackSummary,
} from "@/api/avatarAssets";
import { decisionApi } from "@/api/decision";
import type { PerformanceCue } from "@/stores/avatarPerformance";

export type LifeEventType = "expense" | "habit" | "goal" | "heavy_attachments";

export interface LifeEventMeta {
  category?: string;
  title?: string;
  streak?: number;
  weeklyGoalJustMet?: boolean;
  attachmentCount?: number;
}

export interface StoredAvatarPrefs {
  selectedPackId: string;
  eyeTrackingEnabled: boolean;
  chatStageExpanded: boolean;
}

const PREFS_KEY = "wasat_avatar_prefs_v2";
const FOOD_KEYWORD_RE =
  /食|餐|飲|飯|麵|茶|咖啡|飲料|零食|甜點|早|午|晚|宵夜|便當|火鍋|拉麵|food|meal|drink|coffee|cafe|lunch|dinner/i;

export function readAvatarPrefs(): StoredAvatarPrefs {
  const def: StoredAvatarPrefs = { selectedPackId: "auto", eyeTrackingEnabled: true, chatStageExpanded: true };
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

export function saveAvatarPrefs(prefs: StoredAvatarPrefs): void {
  try { localStorage.setItem(PREFS_KEY, JSON.stringify(prefs)); } catch { /* ignore */ }
}

export function pickAvatarPack(
  catalog: IkiAvatarPackSummary[],
  id: string
): { pack: IkiAvatarPackSummary | null; resolvedId: string } {
  const clean = id.trim();
  if (clean === "none") return { pack: null, resolvedId: "none" };
  if (clean === "auto" || !clean) return { pack: catalog[0] ?? null, resolvedId: "auto" };
  const exact = catalog.find((p) => p.id.toLowerCase() === clean.toLowerCase());
  return exact ? { pack: exact, resolvedId: exact.id } : { pack: catalog[0] ?? null, resolvedId: "auto" };
}

function pickSupportedExpr(pack: IkiAvatarPackSummary | null, candidates: readonly string[]): string {
  if (!pack || pack.expressions.length === 0) return candidates[candidates.length - 1] ?? "smile";
  const exprMap = new Map(pack.expressions.map((e) => [e.toLowerCase(), e]));
  for (const cand of candidates) {
    const exact = exprMap.get(cand.toLowerCase());
    if (exact) return exact;
  }
  return candidates[candidates.length - 1] ?? "smile";
}

export function buildLifeEventCue(
  eventType: LifeEventType,
  meta: LifeEventMeta | undefined,
  pack: IkiAvatarPackSummary | null
): PerformanceCue {
  if (eventType === "expense") {
    const text = `${meta?.category ?? ""} ${meta?.title ?? ""}`;
    if (FOOD_KEYWORD_RE.test(text)) {
      return {
        expression: pickSupportedExpr(pack, ["yummy", "fang_happy", "laugh", "smile"]),
        motion: "Tilt", outerParticle: "sparkle", holdMs: 4200,
      };
    }
    return {
      expression: pickSupportedExpr(pack, ["fang_happy", "smile", "laugh"]),
      motion: "Nod", outerParticle: "sparkle", holdMs: 3800,
    };
  }
  if (eventType === "habit") {
    const streak = meta?.streak ?? 0;
    const isMilestone = Boolean(meta?.weeklyGoalJustMet) || (streak >= 7 && streak % 7 === 0);
    if (isMilestone) {
      return {
        expression: pickSupportedExpr(pack, ["teary_joy", "starry", "fang_happy", "laugh"]),
        motion: "Bounce", outerParticle: "heart", holdMs: 4800,
      };
    }
    return {
      expression: pickSupportedExpr(pack, ["fang_happy", "laugh", "smile"]),
      motion: "Bounce", outerParticle: "sparkle", holdMs: 4000,
    };
  }
  if (eventType === "goal") {
    return {
      expression: pickSupportedExpr(pack, ["starry", "teary_joy", "fang_happy", "laugh"]),
      motion: "Bounce", outerParticle: "heart", holdMs: 5000,
    };
  }
  return {
    expression: pickSupportedExpr(pack, ["dizzy", "squeeze", "surprised"]),
    motion: "Shake", outerParticle: "none", holdMs: 1800,
  };
}

export function syncPackCapabilitiesToServer(pack: IkiAvatarPackSummary | null): void {
  if (!pack) return;
  const sem = pack.customSemantics;
  const disabledMotions = (sem?.disabledMotions ?? []).filter((m) => m.trim().length > 0);
  const disabledSet = new Set(disabledMotions.map((m) => m.trim().toLowerCase()));
  const enabledMotions = pack.motions.filter((m) => !disabledSet.has(m.toLowerCase()));

  void decisionApi
    .syncAvatarCapabilities({
      pack_id: pack.id,
      pack_name: pack.name,
      persona_style: sem?.personaStyle?.trim() ?? "",
      disabled_motions: disabledMotions,
      expressions: pack.expressions.map((id) => {
        const entry = findCaseInsensitiveEntry(sem?.expressions, id);
        return {
          id,
          label: getExpressionLabel(id, pack),
          cue: (entry?.cue ?? entry?.prompt ?? "").trim(),
          default_motion: entry?.defaultMotion?.trim() || null,
        };
      }),
      motions: enabledMotions.map((id) => ({
        id, label: getMotionLabel(id, pack),
        cue: readSemanticCue(findCaseInsensitiveEntry(sem?.motions, id)),
      })),
      loops: pack.loops,
      fx_params: pack.fxParams.map((id) => ({
        id, label: getFxLabel(id, pack),
        cue: readSemanticCue(findCaseInsensitiveEntry(sem?.fx, id)),
      })),
      outer_particles: ["none", "zzz", "music", "sparkle", "heart"],
    })
    .catch(() => undefined);
}
