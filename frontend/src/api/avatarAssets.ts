import type { IkiModel } from "@ikijs/format";

export type AvatarPackSource = "official" | "custom";
export type AvatarFxOverrides = Record<string, number>;
export type OuterParticleType = "none" | "zzz" | "music" | "sparkle" | "heart";
export type SemanticLabelOrObj = string | { label?: string; cue?: string };

export interface AvatarExpressionSemantics {
  label?: string; cue?: string; prompt?: string;
  defaultMotion?: string; defaultLoop?: string; outerParticle?: OuterParticleType;
}
export interface AvatarPokeCueMeta {
  expression?: string | null; motion?: string; loop?: string;
  outerParticle?: OuterParticleType; holdMs?: number;
}
export interface AvatarPokeLadder {
  light?: AvatarPokeCueMeta[]; medium?: AvatarPokeCueMeta[]; heavy?: AvatarPokeCueMeta[];
}
export interface AvatarFramingOverride { x?: number; y?: number; size?: number; }

export interface AvatarCustomSemantics {
  displayName?: string;
  defaultExpression?: string;
  disabledMotions?: string[];
  winkAlternates?: string[];
  exposedFx?: string[];
  personaStyle?: string;
  expressions?: Record<string, AvatarExpressionSemantics>;
  motions?: Record<string, SemanticLabelOrObj>;
  loops?: Record<string, SemanticLabelOrObj>;
  fx?: Record<string, SemanticLabelOrObj>;
  customFx?: string[];
  pokeLadder?: AvatarPokeLadder;
  framingOverride?: AvatarFramingOverride;
}

export interface IkiAvatarPackSummary {
  id: string; slug: string; source: AvatarPackSource; name: string; ikiUrl: string;
  expressions: string[]; motions: string[]; loops: string[]; fxParams: string[];
  customSemantics?: AvatarCustomSemantics;
}
export interface AvatarCatalog { version: number; packs: IkiAvatarPackSummary[]; }

export const DEFAULT_EXPRESSION_LABELS: Record<string, string> = {
  smile_closed: "閉口微笑", smile: "微笑", fang_happy: "虎牙燦笑", laugh: "開心大笑",
  teary_joy: "感動淚笑", wink: "眨眼", wink_l: "左眨眼", angry: "生氣",
  sad: "失落", surprised: "驚訝", shy: "害羞", shy_love: "心動羞怯",
  love: "滿眼愛心", nervous: "緊張", relieved: "安心", smug: "得意壞笑",
  unimpressed: "無語", squeeze: "緊閉擠眼", disgusted: "嫌棄驚駭", panic: "爆笑慌張",
  tsundere: "傲嬌嘟嘴", playful: "得意貓嘴", starry: "星星眼", dizzy: "頭暈目眩",
  crying: "淚眼大哭", yummy: "嘴饞美味", mischievous: "小惡魔壞笑", teary_tease: "淚眼吐舌",
};

export const DEFAULT_MOTION_LABELS: Record<string, string> = {
  Nod: "點頭", Shake: "搖頭", Tilt: "歪頭", Flinch: "嚇一跳", Bounce: "雀躍彈跳",
  Droop: "垂頭失落", Wink: "單眼俏皮", Giggle: "輕笑", Bow: "鞠躬", TurnAway: "傲嬌別頭",
};

export const DEFAULT_LOOP_LABELS: Record<string, string> = {
  Idle: "自然待機", Listening: "專注聆聽", Thinking: "思考中", Swaying: "輕快搖曳",
};

export const DEFAULT_FX_LABELS: Record<string, string> = {
  ParamFxGloomMid: "陰影(輕)", ParamFxGloomHeavy: "陰影(重)", ParamFxGloom: "陰影(無語)",
  ParamFxSweatSingle: "冷汗(單)", ParamFxSweatDouble: "冷汗(雙)", ParamFxAngerVein: "額角青筋",
};

const EMPTY_CATALOG: AvatarCatalog = { version: 2, packs: [] };
const MAX_CACHED_MODELS = 3;
const ikiJsonCache = new Map<string, Promise<string>>();
const ikiParsedModelCache = new Map<string, Promise<IkiModel>>();

const isRecord = (v: unknown): v is Record<string, unknown> => Boolean(v) && typeof v === "object" && !Array.isArray(v);
const isStringArray = (v: unknown): v is string[] => Array.isArray(v) && v.every((i) => typeof i === "string");
const isValidPack = (v: unknown): v is IkiAvatarPackSummary =>
  isRecord(v) && typeof v.id === "string" && typeof v.slug === "string" &&
  (v.source === "official" || v.source === "custom") && typeof v.name === "string" &&
  typeof v.ikiUrl === "string" && isStringArray(v.expressions) && isStringArray(v.motions) &&
  isStringArray(v.loops) && isStringArray(v.fxParams);

export function findCaseInsensitiveEntry<T>(map: Record<string, T> | undefined, id: string): T | undefined {
  if (!map) return undefined;
  if (Object.prototype.hasOwnProperty.call(map, id)) return map[id];
  const lower = id.toLowerCase();
  for (const [k, v] of Object.entries(map)) {
    if (k.toLowerCase() === lower) return v;
  }
  return undefined;
}

function readSemanticLabel(entry: SemanticLabelOrObj | undefined): string | null {
  if (typeof entry === "string" && entry.trim()) return entry.trim();
  if (entry && typeof entry === "object" && typeof entry.label === "string" && entry.label.trim()) return entry.label.trim();
  return null;
}

export function readSemanticCue(entry: SemanticLabelOrObj | undefined): string {
  return entry && typeof entry === "object" && typeof entry.cue === "string" ? entry.cue.trim() : "";
}

export function getExpressionLabel(id: string, pack?: IkiAvatarPackSummary | null): string {
  const custom = findCaseInsensitiveEntry(pack?.customSemantics?.expressions, id)?.label;
  return custom?.trim() || findCaseInsensitiveEntry(DEFAULT_EXPRESSION_LABELS, id) || id;
}

export function getMotionLabel(id: string, pack?: IkiAvatarPackSummary | null): string {
  return readSemanticLabel(findCaseInsensitiveEntry(pack?.customSemantics?.motions, id))
    ?? findCaseInsensitiveEntry(DEFAULT_MOTION_LABELS, id) ?? id;
}

export function getLoopLabel(id: string, pack?: IkiAvatarPackSummary | null): string {
  return readSemanticLabel(findCaseInsensitiveEntry(pack?.customSemantics?.loops, id))
    ?? findCaseInsensitiveEntry(DEFAULT_LOOP_LABELS, id) ?? id;
}

export function getFxLabel(id: string, pack?: IkiAvatarPackSummary | null): string {
  return readSemanticLabel(findCaseInsensitiveEntry(pack?.customSemantics?.fx, id))
    ?? findCaseInsensitiveEntry(DEFAULT_FX_LABELS, id) ?? id.replace(/^ParamFx/, "");
}

export async function loadAvatarCatalog(): Promise<AvatarCatalog> {
  try {
    const res = await fetch("/assets/avatar/catalog.json", { cache: "no-cache" });
    if (!res.ok) return EMPTY_CATALOG;
    const raw: unknown = await res.json();
    if (!isRecord(raw) || !Array.isArray(raw.packs)) return EMPTY_CATALOG;
    return { version: typeof raw.version === "number" ? raw.version : 2, packs: raw.packs.filter(isValidPack) };
  } catch {
    return EMPTY_CATALOG;
  }
}

export function loadIkiModelJsonText(ikiUrl: string): Promise<string> {
  const existing = ikiJsonCache.get(ikiUrl);
  if (existing) return existing;
  if (ikiJsonCache.size >= MAX_CACHED_MODELS) {
    const oldestKey = ikiJsonCache.keys().next().value;
    if (oldestKey) ikiJsonCache.delete(oldestKey);
  }
  const task = fetch(ikiUrl, { cache: "no-cache" })
    .then(async (res) => { if (!res.ok) throw new Error(`HTTP ${res.status}`); return res.text(); })
    .catch((err: unknown) => { ikiJsonCache.delete(ikiUrl); throw err; });
  ikiJsonCache.set(ikiUrl, task);
  return task;
}

export function loadParsedIkiModel(
  ikiUrl: string,
  cacheScope: string,
  parseModel: (jsonText: string) => IkiModel
): Promise<IkiModel> {
  const cacheKey = `${cacheScope}::${ikiUrl}`;
  const existing = ikiParsedModelCache.get(cacheKey);
  if (existing) return existing;
  if (ikiParsedModelCache.size >= MAX_CACHED_MODELS) {
    const oldestKey = ikiParsedModelCache.keys().next().value;
    if (oldestKey) ikiParsedModelCache.delete(oldestKey);
  }
  const task = loadIkiModelJsonText(ikiUrl)
    .then((jsonText) => {
      const parsed = parseModel(jsonText);
      // Release the raw ~11MB JSON string once parsed into an immutable IkiModel
      ikiJsonCache.delete(ikiUrl);
      return parsed;
    })
    .catch((err: unknown) => {
      ikiParsedModelCache.delete(cacheKey);
      throw err;
    });
  ikiParsedModelCache.set(cacheKey, task);
  return task;
}
