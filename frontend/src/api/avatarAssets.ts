export type AvatarPackSource = "official" | "custom";

export interface AvatarPackSummary {
  id: string;
  slug: string;
  source: AvatarPackSource;
  name: string;
  baseUrl: string;
  manifestUrl: string;
  moodCount: number;
}

export interface AvatarCatalog {
  version: number;
  packs: AvatarPackSummary[];
}

export interface AvatarEyeTrackingConfig {
  enabled: boolean;
  maxShiftPx: number;
  smoothing: number;
  blinkMood: string;
  blinkIntervalMs: [number, number];
  blinkDurationMs: number;
}

export type AvatarMoodEntry =
  | { mode: "layered"; base: string; pupils?: string; overlay?: string; inheritEyesFrom?: string }
  | { mode: "flat"; image: string };

export interface AvatarManifest {
  version: number;
  name?: string;
  displayName?: string;
  characterName?: string;
  characterId?: string;
  canvasSize: number;
  defaultMood: string;
  eyeTracking?: Partial<AvatarEyeTrackingConfig>;
  moods: Record<string, AvatarMoodEntry>;
}

export type ResolvedMoodLayers =
  | { mode: "layered"; moodId: string; baseUrl: string; pupilsUrl: string | null; overlayUrl: string | null }
  | { mode: "flat"; moodId: string; imageUrl: string };

const EMPTY_CATALOG: AvatarCatalog = { version: 1, packs: [] };
const MAX_DECODED_CACHE = 120;
const manifestCache = new Map<string, AvatarManifest>();
const inflightManifests = new Map<string, Promise<AvatarManifest | null>>();
const decodedImageCache = new Map<string, HTMLImageElement>();

const MOOD_FALLBACKS: Record<string, readonly string[]> = {
  thinking_chin: ["thinking_chin", "thinking", "focused", "default"],
  thinking: ["thinking", "thinking_chin", "focused", "default"],
  sleepy_doze: ["sleepy_doze", "sleepy", "default"],
  sleepy_yawn: ["sleepy_yawn", "sleepy", "default"],
  sleepy: ["sleepy", "default"],
  happy_smile: ["happy_smile", "happy", "default"],
  happy: ["happy", "happy_smile", "default"],
  break_water: ["break_water", "caring", "default"],
  break_look_far: ["break_look_far", "caring", "default"],
  break_stretch: ["break_stretch", "caring", "default"],
  break_breathe: ["break_breathe", "caring", "default"],
  playful: ["playful", "happy_smile", "happy", "default"],
  shy: ["shy", "happy_smile", "default"],
  surprised: ["surprised", "default"],
  disgusted: ["disgusted", "surprised", "default"],
  focused: ["focused", "default"],
  caring: ["caring", "happy_smile", "default"],
  blink: ["blink", "default"],
};

const joinUrl = (base: string, rel: string): string =>
  `${base.replace(/\/+$/, "")}/${rel.replace(/^\/+/, "")}`;

const isRecord = (v: unknown): v is Record<string, unknown> =>
  Boolean(v) && typeof v === "object" && !Array.isArray(v);

const isValidPack = (v: unknown): v is AvatarPackSummary =>
  isRecord(v) &&
  typeof v.id === "string" &&
  typeof v.slug === "string" &&
  (v.source === "official" || v.source === "custom") &&
  typeof v.name === "string" &&
  typeof v.baseUrl === "string" &&
  typeof v.manifestUrl === "string" &&
  typeof v.moodCount === "number";

const isValidManifest = (v: unknown): v is AvatarManifest =>
  isRecord(v) && typeof v.defaultMood === "string" && isRecord(v.moods) && Object.keys(v.moods).length > 0;

export async function loadAvatarCatalog(): Promise<AvatarCatalog> {
  try {
    const res = await fetch("/assets/avatar/catalog.json", { cache: "no-cache" });
    if (!res.ok) return EMPTY_CATALOG;
    const raw: unknown = await res.json();
    if (!isRecord(raw) || !Array.isArray(raw.packs)) return EMPTY_CATALOG;
    return { version: typeof raw.version === "number" ? raw.version : 1, packs: raw.packs.filter(isValidPack) };
  } catch {
    return EMPTY_CATALOG;
  }
}

export async function loadAvatarPackManifest(pack: AvatarPackSummary): Promise<AvatarManifest | null> {
  const cached = manifestCache.get(pack.id);
  if (cached) return cached;
  const pending = inflightManifests.get(pack.id);
  if (pending) return pending;
  const task = (async (): Promise<AvatarManifest | null> => {
    try {
      const res = await fetch(pack.manifestUrl, { cache: "no-cache" });
      if (!res.ok) return null;
      const raw: unknown = await res.json();
      if (!isValidManifest(raw)) return null;
      manifestCache.set(pack.id, raw);
      return raw;
    } catch {
      return null;
    } finally {
      inflightManifests.delete(pack.id);
    }
  })();
  inflightManifests.set(pack.id, task);
  return task;
}

export function resolveMoodVisual(manifest: AvatarManifest, baseUrl: string, moodId: string): ResolvedMoodLayers | null {
  const candidates = [...(MOOD_FALLBACKS[moodId] ?? [moodId]), manifest.defaultMood, "default"];
  const key = candidates.find((k) => k && manifest.moods[k]) ?? Object.keys(manifest.moods)[0] ?? null;
  if (!key) return null;
  const entry = manifest.moods[key];
  if (entry.mode === "flat") return { mode: "flat", moodId: key, imageUrl: joinUrl(baseUrl, entry.image) };
  const src = entry.inheritEyesFrom ? manifest.moods[entry.inheritEyesFrom] : undefined;
  const pupils = entry.pupils ?? (src?.mode === "layered" ? src.pupils : undefined);
  const overlay = entry.overlay ?? (src?.mode === "layered" ? src.overlay : undefined);
  return {
    mode: "layered",
    moodId: key,
    baseUrl: joinUrl(baseUrl, entry.base),
    pupilsUrl: pupils ? joinUrl(baseUrl, pupils) : null,
    overlayUrl: overlay ? joinUrl(baseUrl, overlay) : null,
  };
}

function cacheAndDecodeImage(url: string): void {
  if (decodedImageCache.has(url)) return;
  if (decodedImageCache.size >= MAX_DECODED_CACHE) {
    const oldest = decodedImageCache.keys().next().value;
    if (oldest) decodedImageCache.delete(oldest);
  }
  const img = new Image();
  img.decoding = "sync";
  img.src = url;
  decodedImageCache.set(url, img);
  if (typeof img.decode === "function") {
    void img.decode().catch(() => undefined);
  }
}

export function preloadAvatarPack(manifest: AvatarManifest, baseUrl: string): void {
  if (typeof window === "undefined" || typeof Image === "undefined") return;
  for (const moodId of Object.keys(manifest.moods)) {
    const v = resolveMoodVisual(manifest, baseUrl, moodId);
    if (!v) continue;
    const urls =
      v.mode === "flat"
        ? [v.imageUrl]
        : [v.baseUrl, v.pupilsUrl, v.overlayUrl].filter((u): u is string => Boolean(u));
    for (const url of urls) cacheAndDecodeImage(url);
  }
}
