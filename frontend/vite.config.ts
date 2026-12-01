import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    fs: {
      // Bundles the existing project snapshots without moving or rewriting them.
      allow: [".."],
    },
  },
});
