import { expect, test } from "../fixtures";

const widths = [320, 360, 600, 900, 1200, 1440, 1600];
for (const locale of ["en-EG", "ar-EG"]) {
  for (const width of widths) {
    test(`render ${locale} at ${width} px`, async ({ page }, info) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto(`/?lang=${locale}`);
      await page.getByRole("button", { name: locale === "ar-EG" ? /٩:٣٠/ : /9:30/ }).click();
      await page.evaluate(() => document.fonts.ready);
      const name = `patient-${locale}-${width}.png`;
      if (process.env.CAREDESK_SHELL_STRICT_SNAPSHOTS === "1") {
        await expect(page).toHaveScreenshot(name, { fullPage: true, animations: "disabled", maxDiffPixels: 0 });
      } else {
        await page.screenshot({ path: info.outputPath(name), fullPage: true, animations: "disabled" });
      }
    });
  }
  test(`capture asynchronous and authority states in ${locale}`, async ({ page }, info) => {
    const ar = locale === "ar-EG";
    async function capture(name: string) {
      await page.evaluate(() => document.fonts.ready);
      const filename = `${locale}-${name}.png`;
      if (process.env.CAREDESK_SHELL_STRICT_SNAPSHOTS === "1") {
        await expect(page).toHaveScreenshot(filename, { fullPage: true, animations: "disabled", maxDiffPixels: 0 });
      } else {
        await page.screenshot({ path: info.outputPath(filename), fullPage: true, animations: "disabled" });
      }
    }
    await page.setViewportSize({ width: 360, height: 900 });
    await page.clock.install({ time: new Date("2030-12-14T06:00:00Z") });
    await page.goto(`/?lang=${locale}`);
    await page.getByRole("button", { name: ar ? /٩:٣٠/ : /9:30/ }).click();
    await page.getByText(ar ? "خيارات المعاينة" : "Sample controls", { exact: true }).click();
    await page.getByLabel(ar ? "نتيجة التأكيد" : "Confirmation response").selectOption("timeout");
    await page.clock.pauseAt(new Date("2030-12-14T06:01:00Z"));
    await page.getByRole("button", { name: ar ? "أكّد الموعد التجريبي" : "Confirm sample visit" }).click();
    await expect(page.locator('[data-state="pending"]')).toBeVisible();
    await capture("pending");
    await page.clock.runFor(410);
    await expect(page.locator('[data-state="unknown"]')).toBeVisible();
    await capture("unknown");
    await page.getByRole("button", { name: ar ? "تحقّق من الحالة" : "Check status" }).click();
    await page.clock.runFor(260);
    await expect(page.getByRole("heading", { name: ar ? "إيصال تجريبي مؤكد" : "Verified sample receipt" })).toBeVisible();
    await capture("success");
    await page.clock.resume();
    for (const [code, state] of [
      ["empty", "empty"], ["offline", "offline"], ["unavailable", "error"],
      ["scope_changed", "stale"], ["denied", "denied"], ["unauthorized", "expired"],
    ]) {
      await page.goto(`/?view=staff&lang=${locale}`);
      await page.getByText(ar ? "خيارات المعاينة" : "Sample controls", { exact: true }).click();
      await page.getByLabel(ar ? "أمثلة الاستجابات" : "Response examples").selectOption(code);
      await expect(page.locator(`[data-state="${state}"]`)).toBeVisible();
      await capture(state);
    }
    await page.goto(`/?view=staff&lang=${locale}`);
    await page.getByText(ar ? "خيارات المعاينة" : "Sample controls", { exact: true }).click();
    await page.getByRole("button", { name: ar ? "أخّر الرد" : "Delay response" }).click();
    await expect(page.locator('[data-state="loading"]')).toBeVisible();
    await capture("loading");
  });
}
