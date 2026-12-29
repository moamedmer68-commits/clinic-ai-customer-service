import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

const patientPath = /^\/api\/(patients\/(register|login|me|me\/export|me\/sessions(\/[A-Za-z0-9_-]+)?|logout|password-reset\/request|password-reset\/confirm)|patient\/execute)$/;
const publicDirectoryPath = /^\/api\/v1\/directory\/(?:(?:doctors|clinics)(?:\/[a-z0-9-]{1,80})?|specializations|areas|governorates)$/;

export default defineConfig(({ mode }) => {
  const gallery = mode === "shell" || process.env.VITE_CAREDESK_SHELL_GALLERY === "1";
  const env = loadEnv(mode, process.cwd(), "VITE_");
  const workplace = env.VITE_WORKPLACE_GRANTS_ENABLED === "1";
  const discovery = env.VITE_PROVIDER_DISCOVERY_ENABLED === "1";
  return {
  plugins: [react()],
  define: gallery ? { "import.meta.env.VITE_CAREDESK_SHELL_GALLERY": JSON.stringify("1") } : undefined,
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: gallery ? undefined : {
      "^/(api|staff)/": {
        bypass(request) {
          const path = (request.url ?? "").split("?")[0];
          const directory = discovery && publicDirectoryPath.test(path);
          if (!directory && !patientPath.test(path)) return false;
          delete request.headers["x-api-key"];
          delete request.headers["x-staff-review-key"];
          if (directory) {
            delete request.headers.authorization;
            delete request.headers.cookie;
          }
        },
        target: "http://127.0.0.1:" + (process.env.CAREDESK_TEST_API_PORT || "8003"),
        changeOrigin: true,
        rewrite: (path) => (workplace && /^\/api\/v1(?:\/|$)/.test(path)) ||
          (discovery && publicDirectoryPath.test(path.split("?")[0])) ? path : path.replace(/^\/api/, ""),
      },
    },
  },
  };
});
