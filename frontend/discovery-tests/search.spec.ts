import { expect, test } from "@playwright/test";
import { checkAccessibility, fixtureDirectory } from "./fixtures";

test("Arabic guest filters by specialty and area, sorts and sees localized verified providers", async ({ page }, info) => {
  const fixture = await fixtureDirectory(page);
  await page.setViewportSize({ width: 360, height: 820 });
  await page.goto("/?lang=ar-EG");
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await page.getByLabel("اسم الدكتور أو العيادة").fill("سارة ٢");
  await page.getByLabel("المحافظة").selectOption("cairo");
  await page.getByLabel("المنطقة").selectOption("nasr");
  await page.getByRole("button", { name: "ابحث", exact: true }).click();
  await expect(page.getByRole("link", { name: "د. سارة عادل" })).toHaveCount(2);
  await page.getByLabel("الترتيب").selectOption("price");
  await expect.poll(() => fixture.queries.at(-1)?.get("sort")).toBe("price");
  expect(fixture.queries.at(-1)?.get("q")).toBe("سارة ٢");
  expect(fixture.queries.at(-1)?.get("area")).toBe("nasr");
  expect(new URL(page.url()).searchParams.has("q")).toBe(false);
  const filters = page.getByRole("button", { name: "الفلاتر", exact: true });
  await filters.click();
  const drawer = page.getByRole("dialog");
  await expect(drawer).toBeVisible();
  await drawer.getByLabel("التخصص").selectOption("cardiology");
  await drawer.getByRole("button", { name: "طبّق الفلاتر" }).click();
  await expect(filters).toBeFocused();
  await expect.poll(() => fixture.queries.at(-1)?.get("specialty")).toBe("cardiology");
  await expect(page.getByRole("link", { name: "د. سارة عادل" })).toHaveCount(2);
  await checkAccessibility(page);
  await page.screenshot({ path: info.outputPath("search-ar-EG-360.png"), fullPage: true });
});

test("opening an unavailable date search permits deliberate recovery", async ({ page }) => {
  const fixture = await fixtureDirectory(page);
  await page.goto("/search?area=nasr&date=2026-12-29&lang=en-EG");
  await expect(page.getByText("Date filtering is unavailable", { exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "Dr. Sara Adel" })).toHaveCount(0);
  await page.getByRole("button", { name: "Search without a date" }).click();
  await expect(page.getByRole("link", { name: "Dr. Sara Adel" })).toHaveCount(2);
  expect(fixture.queries.at(-1)?.get("area")).toBe("nasr");
  expect(fixture.queries.at(-1)?.has("date")).toBe(false);
});

for (const locale of ["en-EG", "ar-EG"]) {
  test(`search reflows across supported widths in ${locale}`, async ({ page }) => {
    await fixtureDirectory(page);
    await page.setViewportSize({ width: 320, height: 800 });
    await page.goto(`/search?lang=${locale}`);
    await expect(page.locator(".cat-provider")).toHaveCount(2);
    for (const width of [320, 360, 600, 900, 1200, 1440, 1600]) {
      await page.setViewportSize({ width, height: 800 });
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    }
    await checkAccessibility(page);
    await page.setViewportSize({ width: 320, height: 800 });
    await checkAccessibility(page);
  });
}

test("keyboard focus stays visible with forced colors and enlarged text", async ({ page }) => {
  await fixtureDirectory(page);
  await page.setViewportSize({ width: 680, height: 900 });
  await page.emulateMedia({ forcedColors: "active", reducedMotion: "reduce" });
  await page.goto("/search?lang=en-EG");
  await expect(page.getByRole("link", { name: "Dr. Sara Adel" })).toHaveCount(2);
  await page.addStyleTag({ content: "html { font-size: 200% }" });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(680);
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("main")).toBeFocused();
  await page.getByRole("button", { name: "Filters" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("button", { name: "Filters" })).toBeFocused();
});
