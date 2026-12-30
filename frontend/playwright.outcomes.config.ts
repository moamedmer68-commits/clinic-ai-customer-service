import { defineConfig, devices } from "@playwright/test";

const port = process.env.CAREDESK_OUTCOMES_PORT ?? "5221";
const url = "http://127.0.0.1:" + port;

export default defineConfig({
  testDir: "./outcomes-tests",
  outputDir: "./test-results/outcomes",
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
    env: { VITE_OUTCOMES_ENABLED: "1" },
  },
});
