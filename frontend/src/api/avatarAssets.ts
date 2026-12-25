export type AvatarPackSource = "official" | "custom";

export type AvatarFxOverrides = Record<string, number>;

export type OuterParticleType = "none" | "zzz" | "music" | "sparkle" | "heart";

export interface AvatarCustomSemantics {
  expressions?: Record<string, { label?: string; prompt?: string; outerParticle?: string }>;
  motions?: Record<string, string>;
  loops?: Record<string, string>;
  fx?: Record<string, string>;
  customFx?: string[];
  displayName?: string;
}

export interface IkiAvatarPackSummary {
  id: string;
  slug: string;
  source: AvatarPackSource;
  name: string;
  ikiUrl: string;
  expressions: string[];
  motions: string[];
  loops: string[];
  fxParams: string[];
  customSemantics?: AvatarCustomSemantics;
}

export interface AvatarCatalog {
  version: number;
  packs: IkiAvatarPackSummary[];
}

export const DEFAULT_EXPRESSION_LABELS: Record<string, string> = {
  smile: "微笑",
  laugh: "開心大笑",
  wink: "眨眼",
  angry: "生氣",
  sad: "失落",
  surprised: "驚訝",
  shy: "害羞",
  nervous: "緊張",
  relieved: "安心",
  smug: "得意壞笑",
  unimpressed: "無語",
  squeeze: "緊閉擠眼",
  disgusted: "嫌棄驚駭",
  panic: "爆笑慌張",
  tsundere: "傲嬌嘟嘴",
  playful: "得意貓嘴",
};

export const DEFAULT_MOTION_LABELS: Record<string, string> = {
  Nod: "點頭",
  Shake: "搖頭",
  Tilt: "歪頭",
  Flinch: "嚇一跳",
  Bounce: "雀躍彈跳",
  Droop: "垂頭失落",
  Wink: "單眼俏皮",
  Giggle: "輕笑",
  Bow: "鞠躬",
  TurnAway: "傲嬌別頭",
};

export const DEFAULT_LOOP_LABELS: Record<string, string> = {
  Idle: "自然待機",
  Listening: "專注聆聽",
  Thinking: "思考中",
  Swaying: "輕快搖曳",
};

export const DEFAULT_FX_LABELS: Record<string, string> = {
  ParamFxGloomMid: "陰影(輕)",
  ParamFxGloomHeavy: "陰影(重)",
  ParamFxSweatSingle: "冷汗(單)",
  ParamFxSweatDouble: "冷汗(雙)",
  ParamFxAngerVein: "額角青筋",
};

const EMPTY_CATALOG: AvatarCatalog = { version: 2, packs: [] };
const ikiJsonCache = new Map<string, Promise<string>>();

const isRecord = (v: unknown): v is Record<string, unknown> =>
  Boolean(v) && typeof v === "object" && !Array.isArray(v);

const isStringArray = (v: unknown): v is string[] =>
  Array.isArray(v) && v.every((item) => typeof item === "string");

const isValidPack = (v: unknown): v is IkiAvatarPackSummary =>
  isRecord(v) &&
  typeof v.id === "string" &&
  typeof v.slug === "string" &&
  (v.source === "official" || v.source === "custom") &&
  typeof v.name === "string" &&
  typeof v.ikiUrl === "string" &&
  isStringArray(v.expressions) &&
  isStringArray(v.motions) &&
  isStringArray(v.loops) &&
  isStringArray(v.fxParams);

function lookupCaseInsensitive(map: Record<string, string>, id: string): string | null {
  if (map[id]) return map[id];
  const lower = id.toLowerCase();
  for (const [k, v] of Object.entries(map)) {
    if (k.toLowerCase() === lower) return v;
  }
  return null;
}

export function getExpressionLabel(id: string, pack?: IkiAvatarPackSummary | null): string {
  const custom = pack?.customSemantics?.expressions?.[id]?.label;
  if (custom && custom.trim()) return custom.trim();
  return lookupCaseInsensitive(DEFAULT_EXPRESSION_LABELS, id) ?? id;
}

export function getMotionLabel(id: string, pack?: IkiAvatarPackSummary | null): string {
  const custom = pack?.customSemantics?.motions?.[id];
  if (custom && custom.trim()) return custom.trim();
  return lookupCaseInsensitive(DEFAULT_MOTION_LABELS, id) ?? id;
}

export function getLoopLabel(id: string, pack?: IkiAvatarPackSummary | null): string {
  const custom = pack?.customSemantics?.loops?.[id];
  if (custom && custom.trim()) return custom.trim();
  return lookupCaseInsensitive(DEFAULT_LOOP_LABELS, id) ?? id;
}

export function getFxLabel(id: string, pack?: IkiAvatarPackSummary | null): string {
  const custom = pack?.customSemantics?.fx?.[id];
  if (custom && custom.trim()) return custom.trim();
  return lookupCaseInsensitive(DEFAULT_FX_LABELS, id) ?? id.replace(/^ParamFx/, "");
}

export async function loadAvatarCatalog(): Promise<AvatarCatalog> {
  try {
    const res = await fetch("/assets/avatar/catalog.json", { cache: "no-cache" });
    if (!res.ok) return EMPTY_CATALOG;
    const raw: unknown = await res.json();
    if (!isRecord(raw) || !Array.isArray(raw.packs)) return EMPTY_CATALOG;
    return {
      version: typeof raw.version === "number" ? raw.version : 2,
      packs: raw.packs.filter(isValidPack),
    };
  } catch {
    return EMPTY_CATALOG;
  }
}

export function loadIkiModelJsonText(ikiUrl: string): Promise<string> {
  const existing = ikiJsonCache.get(ikiUrl);
  if (existing) return existing;
  const task = fetch(ikiUrl, { cache: "no-cache" })
    .then(async (res) => {
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return res.text();
    })
    .catch((err: unknown) => {
      ikiJsonCache.delete(ikiUrl);
      throw err;
    });
  ikiJsonCache.set(ikiUrl, task);
  return task;
}
