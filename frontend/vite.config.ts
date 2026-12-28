import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

const patientPath = /^\/api\/(patients\/(register|login|me|me\/export|me\/sessions(\/[A-Za-z0-9_-]+)?|logout|password-reset\/request|password-reset\/confirm)|patient\/execute)$/;
const schedulingPath = /^\/api\/v1\/(?:auth\/(?:login|logout|mfa\/verify)|me\/workplaces|clinics\/[^/]+\/branches\/[^/]+\/(?:hours|slots|exceptions(?:\/(?:preview|[^/]+(?:\/reopen)?))?))$/;

export default defineConfig(({ mode }) => {
  const gallery = mode === "shell" || process.env.VITE_CAREDESK_SHELL_GALLERY === "1";
  const env = loadEnv(mode, process.cwd(), "VITE_");
  const workplace = env.VITE_WORKPLACE_GRANTS_ENABLED === "1";
  const scheduling = env.VITE_DOCTOR_INVENTORY_ENABLED === "1";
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
          if (!patientPath.test((request.url ?? "").split("?")[0])) return false;
          delete request.headers["x-api-key"];
          delete request.headers["x-staff-review-key"];
        },
        target: "http://127.0.0.1:" + (process.env.CAREDESK_TEST_API_PORT || "8003"),
        changeOrigin: true,
        rewrite: (path) => {
          if ((workplace && /^\/api\/v1(?:\/|$)/.test(path)) || (scheduling && schedulingPath.test(path.split("?")[0]))) return path;
          return path.replace(/^\/api/, "");
        },
      },
    },
  },
  };
});
