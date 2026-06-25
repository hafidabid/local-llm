/// <reference types="vitest/config" />
import { defineConfig, createLogger } from "vite";
import react from "@vitejs/plugin-react";
import path from "node:path";

const BACKEND = "http://127.0.0.1:8000";

/**
 * Filter the benign "ws proxy socket error: ECONNRESET" noise.
 *
 * Vite proxies our WebSocket endpoints (/ws/chat, /ws/metrics) to the FastAPI
 * backend. Whenever the browser closes a proxied socket — React StrictMode's
 * dev double-mount, an HMR reload, or the metrics/chat client reconnecting —
 * the upstream socket resets and Vite logs an ECONNRESET. It is harmless, so
 * we drop just that message and pass everything else through unchanged.
 */
const logger = createLogger();
const baseError = logger.error;
logger.error = (msg, options) => {
  const text = typeof msg === "string" ? msg : String(msg ?? "");
  if (text.includes("ws proxy socket error") || text.includes("ECONNRESET")) {
    return;
  }
  baseError(msg, options);
};

/** Attach defensive error handlers so a reset never bubbles as unhandled. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const quietProxy = (proxy: any) => {
  proxy.on("error", () => {
    /* swallowed: benign client-side socket close/reset */
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  proxy.on("proxyReqWs", (_proxyReq: any, _req: any, socket: any) => {
    socket?.on?.("error", () => {
      /* swallowed: ws upstream reset on client close */
    });
  });
};

export default defineConfig({
  customLogger: logger,
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  server: {
    proxy: {
      "/api": { target: BACKEND, changeOrigin: true, configure: quietProxy },
      "/v1": { target: BACKEND, changeOrigin: true, configure: quietProxy },
      "/health": { target: BACKEND, changeOrigin: true, configure: quietProxy },
      "/ws": { target: BACKEND, changeOrigin: true, ws: true, configure: quietProxy },
    },
  },
  build: {
    outDir: "dist",
    chunkSizeWarningLimit: 900,
    rollupOptions: {
      output: {
        manualChunks: {
          "vendor-react": ["react", "react-dom"],
          "vendor-query": ["@tanstack/react-query"],
          "vendor-motion": ["framer-motion"],
          "vendor-markdown": ["react-markdown", "remark-gfm", "rehype-sanitize"],
        },
      },
    },
  },
  test: {
    globals: true,
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    css: false,
  },
});
