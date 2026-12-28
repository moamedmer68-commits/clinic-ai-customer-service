import { defineConfig, devices } from "@playwright/test";

const port = process.env.CAREDESK_WORKPLACE_PORT ?? "5177";
const url = `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: "./workplace-tests",
  outputDir: "./test-results/workplace-grants",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: url,
    reducedMotion: "reduce",
    timezoneId: "Africa/Cairo",
    channel: process.env.CAREDESK_SHELL_EDGE === "1" ? "msedge" : undefined,
  },
  webServer: process.env.CAREDESK_WORKPLACE_MANUAL_SERVER === "1" ? undefined : {
    command: `node node_modules/vite/bin/vite.js --host 127.0.0.1 --port ${port} --strictPort`,
    url,
    reuseExistingServer: false,
    env: { VITE_WORKPLACE_GRANTS_ENABLED: "1" },
  },
});
