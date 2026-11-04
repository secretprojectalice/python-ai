import path from "node:path";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": path.resolve(import.meta.dirname, "src") } },
  // 127.0.0.1, not localhost: Node may resolve localhost to ::1 while uvicorn binds IPv4 only.
  server: { proxy: { "/api": process.env.API_TARGET ?? "http://127.0.0.1:8000" } },
  // Local-only app: the main bundle is ~750 kB; Monaco (~2.7 MB) loads lazily on exercise pages.
  build: { chunkSizeWarningLimit: 3000 },
  test: { environment: "jsdom", setupFiles: ["./src/test/setup.ts"], css: false },
});
