import { devices } from "@playwright/test";
import { readdir, readFile } from "node:fs/promises";
import { gzipSync } from "node:zlib";
import { test, expect } from "../fixtures";

test("cold Pixel 5 public shell performance budgets in both languages", async ({ browser, baseURL }) => {
  test.setTimeout(360_000);
  const assets = new URL("../../test-results/shell-build/assets/", import.meta.url);
  const names = await readdir(assets);
  const gzipBytes = (await Promise.all(names.filter((name) => /\.(woff2|css|js)$/.test(name)).map(async (name) => {
    const content = await readFile(new URL(name, assets));
    return name.endsWith(".woff2") ? content.length : gzipSync(content).length;
  }))).reduce((sum, bytes) => sum + bytes, 0);
  expect(gzipBytes).toBeLessThanOrEqual(200 * 1024);
  for (const locale of ["en-EG", "ar-EG"]) {
    const observations = { LCP: [] as number[], INP: [] as number[], CLS: [] as number[] };
    for (let trial = 0; trial < 20; trial++) {
      const context = await browser.newContext({ ...devices["Pixel 5"], locale, timezoneId: "Africa/Cairo" });
      try {
        const unexpected: string[] = [];
        await context.route("**/*", async (route) => {
          const url = new URL(route.request().url());
          if (url.origin !== baseURL || /^\/(api|staff)\//.test(url.pathname)) {
            unexpected.push(url.pathname);
            return route.abort();
          }
          return route.continue();
        });
        const page = await context.newPage();
        const session = await context.newCDPSession(page);
        await session.send("Network.enable");
        await session.send("Network.setCacheDisabled", { cacheDisabled: true });
        await session.send("Network.emulateNetworkConditions", {
          offline: false, latency: 150, downloadThroughput: 1_600_000 / 8, uploadThroughput: 750_000 / 8, connectionType: "cellular4g",
        });
        await session.send("Emulation.setCPUThrottlingRate", { rate: 4 });
        await page.goto(`${baseURL}/?lang=${locale}`);
        const time = page.getByRole("button", { name: locale === "ar-EG" ? /٩:٣٠/ : /9:30/ });
        await time.waitFor();
        await page.evaluate(() => document.fonts.ready);
        await time.tap();
        await page.waitForTimeout(300);
        await page.getByTestId("shell-language").tap();
        await page.evaluate(() => document.fonts.ready);
        await page.waitForTimeout(300);
        await page.getByTestId("shell-language").tap();
        await page.waitForTimeout(350);
        await page.evaluate(() => window.dispatchEvent(new Event("visibilitychange")));
        const result = await page.evaluate(() => (window as Window & { shellVitals?: Record<string, number> }).shellVitals);
        expect(unexpected).toEqual([]);
        for (const name of Object.keys(observations) as (keyof typeof observations)[]) {
          expect(result?.[name], `${locale} cold trial ${trial + 1} ${name}`).toBeDefined();
          observations[name].push(result![name]);
        }
      } finally { await context.close(); }
    }
    const percentile = (samples: number[]) => samples.sort((a, b) => a - b)[Math.ceil(samples.length * .75) - 1];
    const metrics = { LCP: percentile(observations.LCP), INP: percentile(observations.INP), CLS: percentile(observations.CLS) };
    console.log(JSON.stringify({ locale, samples: 20, gzipBytes, ...metrics }));
    expect.soft(metrics.LCP, `${locale} p75 LCP`).toBeLessThanOrEqual(2500);
    expect.soft(metrics.INP, `${locale} p75 INP`).toBeLessThanOrEqual(200);
    expect.soft(metrics.CLS, `${locale} p75 CLS`).toBeLessThanOrEqual(.1);
  }
});
