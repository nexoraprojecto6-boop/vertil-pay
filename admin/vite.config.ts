import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5174,
    proxy: { "/api": { target: process.env.VITE_DEV_API ?? "http://localhost:8000", changeOrigin: false } },
  },
  build: { sourcemap: false },
});
