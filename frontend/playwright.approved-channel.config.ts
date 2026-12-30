import { defineConfig, devices } from "@playwright/test";

const port = process.env.CAREDESK_APPROVED_CHANNEL_PORT ?? "5222";
const url = "http://127.0.0.1:" + port;

export default defineConfig({
  testDir: "./approved-channel-tests",
  outputDir: "./test-results/approved-channel",
  use: {
    ...devices["Desktop Chrome"],
    timezoneId: "Africa/Cairo",
    baseURL: url,
    channel: process.env.CAREDESK_SHELL_EDGE === "1" ? "msedge" : undefined,
  },
  webServer: {
    command: "node node_modules/vite/bin/vite.js --host 127.0.0.1 --port " + port + " --strictPort",
    url,
    reuseExistingServer: false,
    env: { VITE_APPROVED_CHANNEL_ENABLED: "1" },
  },
});
