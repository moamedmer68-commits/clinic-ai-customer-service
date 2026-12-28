import axe from "axe-core";
import type { Page } from "@playwright/test";
import { expect, test } from "../fixtures";

async function scan(page: Page) {
  await page.addScriptTag({ content: axe.source });
  const violations = await page.evaluate(async () => {
    const scanner = (window as Window & { axe: typeof axe }).axe;
    const results = await scanner.run(".cd-shell", { runOnly: { type: "tag", values: [
      "wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa",
    ] } });
    return results.violations.map(({ id, impact, nodes }) => ({ id, impact, nodes: nodes.map(({ target }) => target) }));
  });
  expect(violations).toEqual([]);
}

for (const locale of ["en-EG", "ar-EG"]) {
  test(`automated WCAG scans for patient, public, desk, dialog and admin in ${locale}`, async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 850 });
    await page.goto(`/?lang=${locale}`);
    await page.getByRole("button", { name: locale === "ar-EG" ? /٩:٣٠/ : /9:30/ }).click();
    await scan(page);
    await page.goto(`/?lang=${locale}&view=public`);
    await page.getByRole("search").waitFor();
    await scan(page);
    await page.goto(`/?lang=${locale}&view=staff`);
    const open = page.getByRole("button", { name: locale === "ar-EG" ? /افتح الزيارة/ : /Open visit/ }).first();
    await open.waitFor();
    await scan(page);
    await open.click();
    await scan(page);
    await page.goto(`/?lang=${locale}&view=admin`);
    await page.getByRole("heading", { name: locale === "ar-EG" ? "المتابعة" : "Oversight" }).waitFor();
    await scan(page);
  });
}

test("forced colors and reduced motion keep selection and keyboard focus perceivable", async ({ page }) => {
  await page.emulateMedia({ forcedColors: "active", reducedMotion: "reduce" });
  await page.goto("/");
  const choice = page.getByRole("button", { name: /9:30/ });
  await choice.focus();
  await choice.press("Enter");
  await expect(choice).toBeFocused();
  await expect(choice).toHaveAttribute("aria-pressed", "true");
  expect(await choice.evaluate((element) => getComputedStyle(element).outlineWidth)).toBe("3px");
  expect(await page.evaluate(() => matchMedia("(prefers-reduced-motion: reduce)").matches)).toBe(true);
});
