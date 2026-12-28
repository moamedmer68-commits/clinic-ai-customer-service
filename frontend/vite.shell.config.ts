import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";

export default defineConfig({
  root: fileURLToPath(new URL("./shell-preview", import.meta.url)),
  plugins: [react()],
  build: { outDir: "../test-results/shell-build", emptyOutDir: true },
  preview: { host: "127.0.0.1", port: 5176, strictPort: true },
});
