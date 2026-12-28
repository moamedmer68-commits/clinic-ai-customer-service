import { defineConfig, devices } from "@playwright/test";

const performance = process.env.CAREDESK_SHELL_PERF === "1";
const port = performance ? 5176 : 5175;
const baseURL = `http://127.0.0.1:${port}`;
const useEdge = process.env.CAREDESK_SHELL_EDGE === "1";
export default defineConfig({
  testDir: "./shell-tests",
  testMatch: performance ? "**/performance.spec.ts" : "**/*.spec.ts",
  testIgnore: performance ? [] : ["**/performance.spec.ts"],
  outputDir: performance ? "test-results/shell-perf" : "test-results/shell",
  snapshotPathTemplate: "{testDir}/snapshots/{projectName}/{testFilePath}/{arg}{ext}",
  projects: [{ name: useEdge ? "edge-local" : "chromium", use: {
    ...devices["Desktop Chrome"], deviceScaleFactor: 1, channel: useEdge ? "msedge" : undefined,
  } }],
  use: { baseURL, timezoneId: "Africa/Cairo", locale: "en-EG", colorScheme: "light", reducedMotion: "reduce" },
  webServer: process.env.CAREDESK_SHELL_MANUAL_SERVER === "1" ? undefined : {
    command: performance ? "npm run shell:preview" : "npm run shell:dev",
    url: baseURL, reuseExistingServer: false, timeout: 30000,
    env: { VITE_CAREDESK_SHELL_GALLERY: "1" },
  },
  workers: performance ? 1 : 3,
});
