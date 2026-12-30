import { defineConfig, devices } from "@playwright/test";

const port = process.env.CAREDESK_SUBSCRIPTIONS_PORT ?? "5219";
const url = "http://127.0.0.1:" + port;

export default defineConfig({
  testDir: "./subscriptions-tests",
  outputDir: "./test-results/subscriptions",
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
    env: { VITE_SUBSCRIPTIONS_ENABLED: "1" },
  },
});
