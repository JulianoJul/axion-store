import { defineConfig } from "vitest/config";

export default defineConfig({
  server: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/health": "http://127.0.0.1:8000"
    }
  },
  preview: {
    proxy: {}
  },
  build: {
    outDir: "dist",
    emptyOutDir: true
  },
  test: {
    exclude: ["node_modules/**", "dist/**", "tests/e2e/**"]
  }
});
