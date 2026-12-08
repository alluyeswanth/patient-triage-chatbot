import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development, /api and /health are proxied to the FastAPI backend,
// so the browser never needs CORS and never sees any API key.
const backend = process.env.BACKEND_URL || "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    proxy: {
      "/api": backend,
      "/health": backend,
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: "./src/setupTests.js",
  },
});
