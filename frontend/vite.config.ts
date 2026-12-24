import path from "path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { avatarCatalogPlugin } from "./vite-plugins/avatarCatalog.ts";

export default defineConfig({
  plugins: [react(), avatarCatalogPlugin()],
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
