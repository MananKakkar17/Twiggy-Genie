import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const backend = process.env.VITE_DEV_BACKEND || "http://localhost:8000";
const site = (process.env.VITE_SITE_URL || "").replace(/\/+$/, "");

const absolutePreviewImage = {
  name: "absolute-preview-image",
  transformIndexHtml(html) {
    return site ? html.replaceAll('content="/og.png"', `content="${site}/og.png"`) : html;
  },
};

export default defineConfig({
  plugins: [react(), absolutePreviewImage],
  server: {
    port: 5173,
    proxy: {
      "/api": { target: backend, changeOrigin: true },
      "/health": { target: backend, changeOrigin: true },
      "/mcp": { target: backend, changeOrigin: true },
    },
  },
  build: {
    target: "es2022",
    sourcemap: false,
  },
  test: {
    environment: "jsdom",
    include: ["src/**/*.test.js", "src/**/*.test.jsx"],
  },
});
