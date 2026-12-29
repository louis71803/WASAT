import fs from "node:fs";
import path from "node:path";
import type { Plugin, ResolvedConfig } from "vite";

type Source = "official" | "custom";
type SemanticLabelOrObj = string | { label?: string; cue?: string };
interface CustomSemantics {
  displayName?: string;
  defaultExpression?: string;
  disabledMotions?: string[];
  winkAlternates?: string[];
  exposedFx?: string[];
  personaStyle?: string;
  expressions?: Record<string, { label?: string; cue?: string; prompt?: string; defaultMotion?: string; defaultLoop?: string; outerParticle?: string }>;
  motions?: Record<string, SemanticLabelOrObj>;
  loops?: Record<string, SemanticLabelOrObj>;
  fx?: Record<string, SemanticLabelOrObj>;
  customFx?: string[];
  pokeLadder?: Record<string, unknown>;
  framingOverride?: { x?: number; y?: number; size?: number };
}
interface IkiPackEntry {
  id: string; slug: string; source: Source; name: string; ikiUrl: string;
  expressions: string[]; motions: string[]; loops: string[]; fxParams: string[];
  customSemantics?: CustomSemantics;
}

const SOURCES: readonly Source[] = ["official", "custom"];
const CATALOG_URL = "/assets/avatar/catalog.json";
const parseCache = new Map<string, { sig: string; entry: IkiPackEntry | null }>();
const isObj = (v: unknown): v is Record<string, unknown> => Boolean(v) && typeof v === "object" && !Array.isArray(v);

function extractIds(field: unknown): string[] {
  if (Array.isArray(field)) {
    return field.map((i) => (isObj(i) && typeof i.id === "string" ? i.id.trim() : "")).filter(Boolean);
  }
  return isObj(field) ? Object.keys(field).map((k) => k.trim()).filter(Boolean) : [];
}

function readMeta(metaPath: string): CustomSemantics | undefined {
  if (!fs.existsSync(metaPath)) return undefined;
  try {
    const raw: unknown = JSON.parse(fs.readFileSync(metaPath, "utf-8"));
    return isObj(raw) ? (raw as CustomSemantics) : undefined;
  } catch { return undefined; }
}

function fileSig(filePath: string): string {
  try { const st = fs.statSync(filePath); return `${st.mtimeMs}:${st.size}`; } catch { return "missing"; }
}

function resolveFxParams(parsed: Record<string, unknown>, meta?: CustomSemantics): string[] {
  const allParams: string[] = [];
  const paramMap = new Map<string, string>();
  if (Array.isArray(parsed.parameters)) {
    for (const p of parsed.parameters) {
      if (isObj(p) && typeof p.id === "string" && p.id.trim()) {
        const clean = p.id.trim();
        allParams.push(clean);
        paramMap.set(clean.toLowerCase(), clean);
      }
    }
  }
  if (Array.isArray(meta?.exposedFx) && meta.exposedFx.length > 0) {
    const curated: string[] = [];
    const seen = new Set<string>();
    for (const rawId of meta.exposedFx) {
      if (typeof rawId !== "string" || !rawId.trim()) continue;
      const exact = paramMap.get(rawId.trim().toLowerCase());
      if (exact && !seen.has(exact.toLowerCase())) { seen.add(exact.toLowerCase()); curated.push(exact); }
    }
    return curated;
  }
  const fxSet = new Set<string>(allParams.filter((id) => id.startsWith("ParamFx")));
  for (const fxId of meta?.customFx ?? []) {
    if (typeof fxId === "string" && fxId.trim()) fxSet.add(fxId.trim());
  }
  return [...fxSet];
}

function buildEntry(source: Source, slug: string, ikiPath: string, ikiUrl: string, metaPath: string): IkiPackEntry | null {
  const sig = `${fileSig(ikiPath)}|${fileSig(metaPath)}`;
  const cached = parseCache.get(ikiPath);
  if (cached && cached.sig === sig) return cached.entry;
  try {
    const parsed: unknown = JSON.parse(fs.readFileSync(ikiPath, "utf-8"));
    if (!isObj(parsed)) { parseCache.set(ikiPath, { sig, entry: null }); return null; }
    const meta = readMeta(metaPath);
    const disabled = new Set(
      (meta?.disabledMotions ?? []).filter((m): m is string => typeof m === "string" && Boolean(m.trim())).map((m) => m.trim().toLowerCase())
    );
    const motions = extractIds(parsed.motions).filter((m) => !disabled.has(m.toLowerCase()));
    const name =
      (typeof meta?.displayName === "string" && meta.displayName.trim()) ||
      (typeof parsed.name === "string" && parsed.name.trim()) || slug;
    const rawLoops = extractIds(parsed.loops);
    const loops = rawLoops.some((l) => l.toLowerCase() === "idle") ? rawLoops : ["Idle", ...rawLoops];
    const entry: IkiPackEntry = {
      id: `${source}/${slug}`, slug, source, name, ikiUrl,
      expressions: extractIds(parsed.expressions), motions, loops,
      fxParams: resolveFxParams(parsed, meta),
      ...(meta ? { customSemantics: meta } : {}),
    };
    parseCache.set(ikiPath, { sig, entry });
    return entry;
  } catch {
    parseCache.set(ikiPath, { sig, entry: null });
    return null;
  }
}

function scanAvatarCatalog(publicDir: string): { version: 2; packs: IkiPackEntry[] } {
  const packs: IkiPackEntry[] = [];
  const root = path.join(publicDir, "assets", "avatar");
  for (const source of SOURCES) {
    const dir = path.join(root, source);
    if (!fs.existsSync(dir)) continue;
    let entries: fs.Dirent[];
    try { entries = fs.readdirSync(dir, { withFileTypes: true }); } catch { continue; }
    const group: IkiPackEntry[] = [];
    for (const entry of entries) {
      if (entry.name.startsWith(".")) continue;
      if (entry.isFile() && entry.name.toLowerCase().endsWith(".iki")) {
        const slug = entry.name.slice(0, -4);
        if (!slug) continue;
        const pack = buildEntry(source, slug, path.join(dir, entry.name), `/assets/avatar/${source}/${encodeURIComponent(entry.name)}`, path.join(dir, `${slug}.meta.json`));
        if (pack) group.push(pack);
      } else if (entry.isDirectory()) {
        const subDir = path.join(dir, entry.name);
        let files: string[];
        try { files = fs.readdirSync(subDir).filter((f) => !f.startsWith(".") && f.toLowerCase().endsWith(".iki")).sort(); } catch { continue; }
        if (files.length === 0) continue;
        const chosen = files.includes("model.iki") ? "model.iki" : files[0];
        const pack = buildEntry(source, entry.name, path.join(subDir, chosen), `/assets/avatar/${source}/${encodeURIComponent(entry.name)}/${encodeURIComponent(chosen)}`, path.join(subDir, "avatar.meta.json"));
        if (pack) group.push(pack);
      }
    }
    group.sort((a, b) => a.slug.localeCompare(b.slug));
    packs.push(...group);
  }
  return { version: 2, packs };
}

export function avatarCatalogPlugin(): Plugin {
  let publicDir = path.resolve(process.cwd(), "public");
  return {
    name: "wasat-avatar-catalog",
    configResolved(config: ResolvedConfig) { publicDir = path.resolve(config.publicDir); },
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        if (req.method !== "GET" || (req.url ?? "").split("?")[0] !== CATALOG_URL) return next();
        res.statusCode = 200;
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.setHeader("Cache-Control", "no-store");
        res.end(JSON.stringify(scanAvatarCatalog(publicDir), null, 2));
      });
    },
    generateBundle() {
      this.emitFile({ type: "asset", fileName: "assets/avatar/catalog.json", source: JSON.stringify(scanAvatarCatalog(publicDir), null, 2) });
    },
  };
}
