import { defineConfig, devices } from "@playwright/test";

const port = process.env.CAREDESK_SCHEDULING_PORT ?? "5198";
const url = `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: "./scheduling-tests",
  outputDir: "./test-results/doctor-inventory",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: url,
    timezoneId: "Africa/Cairo",
    reducedMotion: "reduce",
    channel: process.env.CAREDESK_SHELL_EDGE === "1" ? "msedge" : undefined,
    launchOptions: process.env.CAREDESK_SCHEDULING_BROWSER_EXECUTABLE
      ? { executablePath: process.env.CAREDESK_SCHEDULING_BROWSER_EXECUTABLE } : undefined,
  },
  webServer: process.env.CAREDESK_SCHEDULING_MANUAL_SERVER === "1" ? undefined : {
    command: `node node_modules/vite/bin/vite.js --host 127.0.0.1 --port ${port} --strictPort`,
    url,
    reuseExistingServer: false,
    env: { VITE_DOCTOR_INVENTORY_ENABLED: "1" },
  },
});
