import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

const apiTarget = process.env.VITE_API_TARGET || "http://127.0.0.1:8000";

const allowedHosts = [
  "localhost",
  "127.0.0.1",
  ".trycloudflare.com",
  ".ngrok-free.app",
  ".ngrok-free.dev",
];

const apiProxy = {
  "/api": {
    target: apiTarget,
    changeOrigin: true,
    xfwd: true,
  },
};

export default defineConfig({
  plugins: [react()],
  server: {
    host: "localhost",
    port: 5173,
    allowedHosts,
    proxy: apiProxy,
  },
  preview: {
    host: "localhost",
    port: 5173,
    allowedHosts,
    proxy: apiProxy,
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: "./src/test/setup.ts",
  },
});
