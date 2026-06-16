import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

/** Backend for local dev; override with env VITE_PROXY_TARGET=http://localhost:8000 */
const proxyTarget = process.env.VITE_PROXY_TARGET || "http://127.0.0.1:8000";

const apiProxy = {
  target: proxyTarget,
  changeOrigin: true,
};

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // Same-origin /api and /v1 → no CORS issues when UI is localhost and API is 127.0.0.1
    proxy: {
      "/api": apiProxy,
      "/v1": apiProxy,
      "/health": apiProxy,
    },
  },
  preview: {
    port: 4173,
    proxy: {
      "/api": apiProxy,
      "/v1": apiProxy,
      "/health": apiProxy,
    },
  },
});
