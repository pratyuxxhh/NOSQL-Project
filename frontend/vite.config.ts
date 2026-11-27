import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: true, // reachable from outside the Docker container
    port: 5173,
  },
  build: {
    chunkSizeWarningLimit: 1000, // cytoscape is large; fine for a demo
  },
});
