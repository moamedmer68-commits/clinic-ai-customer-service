import { defineConfig, devices } from "@playwright/test";

const port = process.env.CAREDESK_PLATFORM_ADMIN_PORT ?? "5220";
const url = "http://127.0.0.1:" + port;

export default defineConfig({
  testDir: "./platform-admin-tests",
  outputDir: "./test-results/platform-admin",
  use: {
    ...devices["Desktop Chrome"],
    timezoneId: "Africa/Cairo",
    reducedMotion: "reduce",
    baseURL: url,
    channel: process.env.CAREDESK_SHELL_EDGE === "1" ? "msedge" : undefined,
  },
  webServer: {
    command: "node node_modules/vite/bin/vite.js --host 127.0.0.1 --port " + port + " --strictPort",
    url,
    reuseExistingServer: false,
    env: { VITE_PLATFORM_ADMIN_ENABLED: "1" },
  },
});
