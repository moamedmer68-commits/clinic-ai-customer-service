import { defineConfig, devices } from "@playwright/test";

const port = process.env.CAREDESK_DIRECTORY_PORT ?? "5180";
const url = `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: "./directory-tests",
  outputDir: "./test-results/clinic-directory",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: url,
    reducedMotion: "reduce",
    timezoneId: "Africa/Cairo",
    channel: process.env.CAREDESK_SHELL_EDGE === "1" ? "msedge" : undefined,
  },
  webServer: process.env.CAREDESK_DIRECTORY_MANUAL_SERVER === "1" ? undefined : {
    command: `node node_modules/vite/bin/vite.js --host 127.0.0.1 --port ${port} --strictPort`,
    url,
    reuseExistingServer: false,
    env: { VITE_CLINIC_DIRECTORY_ENABLED: "1" },
  },
});
