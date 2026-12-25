import fs from "node:fs";
import path from "node:path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { avatarCatalogPlugin } from "./vite-plugins/avatarCatalog.ts";
import { guideDocsPlugin } from "./vite-plugins/guideDocs.ts";

function readIkiStableVersion(): string {
  try {
    const pkgPath = path.resolve(import.meta.dirname, "./package.json");
    const pkg = JSON.parse(fs.readFileSync(pkgPath, "utf-8")) as {
      dependencies?: Record<string, string>;
    };
    const raw = pkg.dependencies?.["@ikijs/engine"] ?? "0.17.0";
    return raw.replace(/^[~^]/, "");
  } catch {
    return "0.17.0";
  }
}

export default defineConfig({
  define: {
    __IKI_STABLE_VERSION__: JSON.stringify(readIkiStableVersion()),
  },
  plugins: [react(), avatarCatalogPlugin(), guideDocsPlugin()],
  resolve: {
    alias: {
      "@": path.resolve(import.meta.dirname, "./src"),
    },
  },
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
      "/ws": {
        target: "ws://localhost:8000",
        ws: true,
      },
    },
  },
});
