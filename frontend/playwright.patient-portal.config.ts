import { defineConfig, devices } from "@playwright/test";

const port = process.env.CAREDESK_PORTAL_PORT ?? "5200";
const url = `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: "./patient-portal-tests",
  outputDir: "./test-results/patient-portal",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: url,
    timezoneId: "Africa/Cairo",
    reducedMotion: "reduce",
    channel: process.env.CAREDESK_PORTAL_BROWSER_EXECUTABLE
      ? undefined
      : (process.env.CAREDESK_SHELL_EDGE === "1" ? "msedge" : undefined),
    launchOptions: process.env.CAREDESK_PORTAL_BROWSER_EXECUTABLE
      ? { executablePath: process.env.CAREDESK_PORTAL_BROWSER_EXECUTABLE } : undefined,
  },
  webServer: process.env.CAREDESK_PORTAL_MANUAL_SERVER === "1" ? undefined : {
    command: `node node_modules/vite/bin/vite.js --host 127.0.0.1 --port ${port} --strictPort`,
    url,
    reuseExistingServer: false,
    env: { VITE_PATIENT_PORTAL_ENABLED: "1" },
  },
});
