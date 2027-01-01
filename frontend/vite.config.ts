import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { projectFeatures } from "./scripts/projectFeatures";

export default defineConfig({
  plugins: [react(), {
    name: "podium-pre-race-columns",
    enforce: "pre",
    transform(source, id) {
      if (!id.endsWith("/combined_features.csv?pre-race")) return;
      return { code: "export default " + JSON.stringify(projectFeatures(source)), map: null };
    },
  }],
  server: {
    fs: {
      // Bundles the existing project snapshots without moving or rewriting them.
      allow: [".."],
    },
  },
});
