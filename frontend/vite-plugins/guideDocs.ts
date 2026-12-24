import fs from "node:fs";
import path from "node:path";
import type { Plugin, ResolvedConfig } from "vite";

const GUIDE_LANGS = ["zh-TW", "en"] as const;
const SAFE_MD_RE = /^[a-z0-9-]+\.md$/;
const SAFE_IMG_RE = /^[a-zA-Z0-9._-]+\.(png|jpg|jpeg|webp|gif)$/i;

const IMAGE_MIME: Record<string, string> = {
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".webp": "image/webp",
  ".gif": "image/gif",
};

function listMatchingFiles(dir: string, pattern: RegExp): string[] {
  if (!fs.existsSync(dir)) return [];
  try {
    return fs
      .readdirSync(dir)
      .filter((name) => pattern.test(name))
      .sort();
  } catch {
    return [];
  }
}

export function guideDocsPlugin(): Plugin {
  let guidesRoot = path.resolve(process.cwd(), "../docs/guides");

  return {
    name: "wasat-guide-docs",
    configResolved(config: ResolvedConfig) {
      guidesRoot = path.resolve(config.root, "../docs/guides");
    },
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        if (req.method !== "GET") {
          next();
          return;
        }
        const cleanUrl = (req.url ?? "").split("?")[0];

        const docMatch = /^\/assets\/guides\/(zh-TW|en)\/([a-z0-9-]+\.md)$/.exec(cleanUrl);
        if (docMatch) {
          const [, lang, filename] = docMatch;
          const filePath = path.join(guidesRoot, lang, filename);
          if (!fs.existsSync(filePath)) {
            next();
            return;
          }
          res.statusCode = 200;
          res.setHeader("Content-Type", "text/markdown; charset=utf-8");
          res.setHeader("Cache-Control", "no-store");
          res.end(fs.readFileSync(filePath, "utf-8"));
          return;
        }

        const imgMatch = /^\/assets\/guides\/images\/([^/]+)$/.exec(cleanUrl);
        if (imgMatch && SAFE_IMG_RE.test(imgMatch[1])) {
          const filename = imgMatch[1];
          const filePath = path.join(guidesRoot, "images", filename);
          if (!fs.existsSync(filePath)) {
            next();
            return;
          }
          const ext = path.extname(filename).toLowerCase();
          res.statusCode = 200;
          res.setHeader("Content-Type", IMAGE_MIME[ext] ?? "application/octet-stream");
          res.setHeader("Cache-Control", "no-store");
          res.end(fs.readFileSync(filePath));
          return;
        }

        next();
      });
    },
    generateBundle() {
      for (const lang of GUIDE_LANGS) {
        const langDir = path.join(guidesRoot, lang);
        for (const filename of listMatchingFiles(langDir, SAFE_MD_RE)) {
          this.emitFile({
            type: "asset",
            fileName: `assets/guides/${lang}/${filename}`,
            source: fs.readFileSync(path.join(langDir, filename), "utf-8"),
          });
        }
      }

      const imagesDir = path.join(guidesRoot, "images");
      for (const filename of listMatchingFiles(imagesDir, SAFE_IMG_RE)) {
        this.emitFile({
          type: "asset",
          fileName: `assets/guides/images/${filename}`,
          source: new Uint8Array(fs.readFileSync(path.join(imagesDir, filename))),
        });
      }
    },
  };
}
