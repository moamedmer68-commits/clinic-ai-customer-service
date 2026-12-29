import { defineConfig, devices } from "@playwright/test";

const port = process.env.CAREDESK_PRIVACY_PORT ?? "5211";
const url = `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: "./privacy-tests",
  outputDir: "./test-results/privacy",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: url,
    timezoneId: "Africa/Cairo",
    reducedMotion: "reduce",
    channel: process.env.CAREDESK_PRIVACY_BROWSER_EXECUTABLE
      ? undefined
      : (process.env.CAREDESK_SHELL_EDGE === "1" ? "msedge" : undefined),
    launchOptions: process.env.CAREDESK_PRIVACY_BROWSER_EXECUTABLE
      ? { executablePath: process.env.CAREDESK_PRIVACY_BROWSER_EXECUTABLE } : undefined,
  },
  webServer: process.env.CAREDESK_PRIVACY_MANUAL_SERVER === "1" ? undefined : {
    command: `node node_modules/vite/bin/vite.js --host 127.0.0.1 --port ${port} --strictPort`,
    url,
    reuseExistingServer: false,
    env: { VITE_PRIVACY_RIGHTS_ENABLED: "1" },
  },
});
