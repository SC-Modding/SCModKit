import { defineConfig } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";

// Tauri serves the built files (dist/); in development it opens the dev server on a fixed port
export default defineConfig(({ command }) => ({
  plugins: [svelte()],
  // a debug build (the Tauri CLI sets TAURI_ENV_DEBUG for `build --debug`; the dev server is one too): the Studio's
  // own checks may answer the Pieces panel's dialogs (picks.ts)
  define: { __SCMK_DEBUG__: JSON.stringify(command === "serve" || process.env.TAURI_ENV_DEBUG === "true") },
  clearScreen: false,
  server: { port: 1420, strictPort: true },
  test: { include: ["src/**/*.test.ts"] },
}));
