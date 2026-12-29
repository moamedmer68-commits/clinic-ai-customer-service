import { defineConfig } from "@playwright/test";
import assistantConfig from "./playwright.assistant.config";

const port = "5234";
const url = `http://127.0.0.1:${port}`;

export default defineConfig({
  ...assistantConfig,
  testDir: "./reception-integration-tests",
  timeout: 60_000,
  outputDir: "./test-results/reception-integration",
  use: { ...assistantConfig.use, baseURL: url },
  webServer: [{
    command: "node reception-integration-tests/relay.mjs",
    port: 8024,
    reuseExistingServer: false,
  }, {
    command: `node node_modules/vite/bin/vite.js --host 127.0.0.1 --port ${port} --strictPort`,
    url,
    reuseExistingServer: false,
    env: {
      CAREDESK_TEST_API_PORT: "8024",
      VITE_PROVIDER_DISCOVERY_ENABLED: "1",
      VITE_PATIENT_PORTAL_ENABLED: "1",
      VITE_AI_RECEPTIONIST_ENABLED: "1",
      VITE_SUPPORT_GOVERNANCE_ENABLED: "1",
    },
  }],
});
