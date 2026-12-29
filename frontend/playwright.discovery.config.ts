import { defineConfig, devices } from "@playwright/test";

const port = process.env.CAREDESK_DISCOVERY_PORT ?? "5191";
const url = `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: "./discovery-tests",
  outputDir: "./test-results/discovery",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: url,
    reducedMotion: "reduce",
    timezoneId: "Africa/Cairo",
    channel: process.env.CAREDESK_DISCOVERY_BROWSER_EXECUTABLE
      ? undefined
      : (process.platform === "win32" ? "msedge" : undefined),
    launchOptions: process.env.CAREDESK_DISCOVERY_BROWSER_EXECUTABLE
      ? { executablePath: process.env.CAREDESK_DISCOVERY_BROWSER_EXECUTABLE } : undefined,
  },
  webServer: process.env.CAREDESK_DISCOVERY_MANUAL_SERVER === "1" ? undefined : {
    command: `node node_modules/vite/bin/vite.js --host 127.0.0.1 --port ${port} --strictPort`,
    url,
    reuseExistingServer: false,
    env: { VITE_PROVIDER_DISCOVERY_ENABLED: "1" },
  },
});
