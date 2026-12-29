import { defineConfig, devices } from "@playwright/test";

const port = process.env.CAREDESK_FINANCE_PORT ?? "5216";
const url = `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: "./finance-tests",
  outputDir: "./test-results/sandbox-finance",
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
      VITE_SANDBOX_PAYMENTS_ENABLED: "1",
      VITE_CLINIC_SHIFT_ENABLED: "1",
      VITE_PATIENT_PORTAL_ENABLED: "1",
    },
  },
});
