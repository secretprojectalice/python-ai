import path from "node:path";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": path.resolve(import.meta.dirname, "src") } },
  // 127.0.0.1, not localhost: Node may resolve localhost to ::1 while uvicorn binds IPv4 only.
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
  // Local-only app: one ~750 kB bundle is fine for now (Monaco in 3b will be split out).
  build: { chunkSizeWarningLimit: 1000 },
  test: { environment: "jsdom", setupFiles: ["./src/test/setup.ts"], css: false },
});
