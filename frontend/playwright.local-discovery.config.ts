import { defineConfig, devices } from "@playwright/test";

const port = process.env.CAREDESK_LOCAL_DISCOVERY_PORT ?? "5217";
const url = `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: "./local-discovery-tests",
  outputDir: "./test-results/local-discovery",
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
    env: {
      VITE_PROVIDER_DISCOVERY_ENABLED: "1",
      VITE_LOCAL_DISCOVERY_ENABLED: "1",
    },
  },
});
