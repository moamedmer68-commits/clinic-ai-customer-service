import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const patientPath = /^\/api\/(patients\/(register|login|me|me\/export|me\/sessions(\/[A-Za-z0-9_-]+)?|logout|password-reset\/request|password-reset\/confirm)|patient\/execute)$/;

export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: {
      "^/(api|staff)/": {
        bypass(request) {
          if (!patientPath.test((request.url ?? "").split("?")[0])) return false;
          delete request.headers["x-api-key"];
          delete request.headers["x-staff-review-key"];
        },
        target: "http://127.0.0.1:" + (process.env.CAREDESK_TEST_API_PORT || "8003"),
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});
