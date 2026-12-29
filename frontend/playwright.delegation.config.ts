import { defineConfig, devices } from "@playwright/test";

const port = process.env.CAREDESK_DELEGATION_PORT ?? "5218";
const url = `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: "./delegation-tests",
  outputDir: "./test-results/delegation",
  use: {
    ...devices["Desktop Chrome"],
    timezoneId: "Africa/Cairo",
    reducedMotion: "reduce",
    baseURL: url,
    channel: process.env.CAREDESK_SHELL_EDGE === "1" ? "msedge" : undefined,
  },
  webServer: {
    command: `node node_modules/vite/bin/vite.js --host 127.0.0.1 --port ${port} --strictPort`,
    url,
    reuseExistingServer: false,
    env: {
      VITE_DELEGATED_ACCESS_ENABLED: "1",
      VITE_PATIENT_FAVORITES_ENABLED: "1",
      VITE_PATIENT_PORTAL_ENABLED: "1",
    },
  },
});
