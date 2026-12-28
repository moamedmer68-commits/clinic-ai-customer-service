import { spawnSync } from "node:child_process";

const result = spawnSync(process.execPath, [
  "node_modules/@playwright/test/cli.js", "test", "--config=playwright.shell.config.ts", ...process.argv.slice(2),
], { stdio: "inherit", env: { ...process.env, CAREDESK_SHELL_PERF: "1" } });
process.exitCode = result.status ?? 1;
