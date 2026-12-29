import { defineConfig, devices } from "@playwright/test";

const port = process.env.CAREDESK_QUEUE_PORT ?? "5215";
const url = `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: "./queue-tests",
  outputDir: "./test-results/queue-updates",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: url,
    timezoneId: "Africa/Cairo",
    reducedMotion: "reduce",
    channel: process.env.CAREDESK_SHELL_EDGE === "1" ? "msedge" : undefined,
  },
  webServer: {
    command: `node node_modules/vite/bin/vite.js --host 127.0.0.1 --port ${port} --strictPort`,
    url,
    reuseExistingServer: false,
    env: { VITE_QUEUE_UPDATES_ENABLED: "1" },
  },
});
