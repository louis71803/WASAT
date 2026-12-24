import path from "path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { avatarCatalogPlugin } from "./vite-plugins/avatarCatalog.ts";
import { guideDocsPlugin } from "./vite-plugins/guideDocs.ts";

export default defineConfig({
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
