import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Em desenvolvimento o proxy evita CORS: /api -> backend FastAPI.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": { target: process.env.VITE_DEV_API ?? "http://localhost:8000", changeOrigin: false } },
  },
  build: { sourcemap: false },
});
