import fs from "node:fs";
import path from "node:path";
import type { Plugin, ResolvedConfig } from "vite";

type Source = "official" | "custom";
interface PackEntry {
  id: string;
  slug: string;
  source: Source;
  name: string;
  baseUrl: string;
  manifestUrl: string;
  moodCount: number;
}

const SOURCES: readonly Source[] = ["official", "custom"];
const CATALOG_URL = "/assets/avatar/catalog.json";

function pickName(m: Record<string, unknown>, slug: string): string {
  for (const k of ["name", "displayName", "characterName", "characterId"]) {
    const v = m[k];
    if (typeof v === "string" && v.trim()) return v.trim();
  }
  return slug;
}

function scanAvatarCatalog(publicDir: string): { version: 1; packs: PackEntry[] } {
  const packs: PackEntry[] = [];
  const root = path.join(publicDir, "assets", "avatar");
  for (const source of SOURCES) {
    const dir = path.join(root, source);
    if (!fs.existsSync(dir)) continue;
    let entries: fs.Dirent[];
    try {
      entries = fs.readdirSync(dir, { withFileTypes: true });
    } catch {
      continue;
    }
    const group: PackEntry[] = [];
    for (const entry of entries) {
      if (!entry.isDirectory() || entry.name.startsWith(".")) continue;
      const slug = entry.name;
      const manifestPath = path.join(dir, slug, "manifest.json");
      if (!fs.existsSync(manifestPath)) continue;
      try {
        const parsed: unknown = JSON.parse(fs.readFileSync(manifestPath, "utf-8"));
        if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) continue;
        const m = parsed as Record<string, unknown>;
        const moods = m.moods;
        const moodCount = moods && typeof moods === "object" && !Array.isArray(moods) ? Object.keys(moods).length : 0;
        const baseUrl = `/assets/avatar/${source}/${slug}`;
        group.push({
          id: `${source}/${slug}`,
          slug,
          source,
          name: pickName(m, slug),
          baseUrl,
          manifestUrl: `${baseUrl}/manifest.json`,
          moodCount,
        });
      } catch {
        // Skip malformed manifest.json
      }
    }
    group.sort((a, b) => a.slug.localeCompare(b.slug));
    packs.push(...group);
  }
  return { version: 1, packs };
}

export function avatarCatalogPlugin(): Plugin {
  let publicDir = path.resolve(process.cwd(), "public");
  return {
    name: "wasat-avatar-catalog",
    configResolved(config: ResolvedConfig) {
      publicDir = path.resolve(config.publicDir);
    },
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        if (req.method !== "GET" || (req.url ?? "").split("?")[0] !== CATALOG_URL) {
          next();
          return;
        }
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
