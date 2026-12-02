import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    // O navegador chama /api no próprio Vite, que repassa ao backend. Assim, a
    // página e a API têm a mesma origem, e não é preciso configurar CORS.
    proxy: {
      "/api": process.env.API_PROXY_TARGET ?? "http://localhost:8001",
    },
    // Alterações feitas no Windows podem não gerar eventos no contêiner
    watch: { usePolling: process.env.WATCH_POLLING === "true" },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    restoreMocks: true,
    unstubGlobals: true,
  },
});
