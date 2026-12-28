import { expect, test } from "../fixtures";

export const widths = [320, 360, 600, 900, 1200, 1440, 1600];
for (const locale of ["en-EG", "ar-EG"]) {
  for (const width of widths) {
    test(`layout and type at ${width} px in ${locale}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto(`/?lang=${locale}`);
      await expect(page.locator("html")).toHaveAttribute("dir", locale === "ar-EG" ? "rtl" : "ltr");
      await page.evaluate(() => document.fonts.ready);
      const language = page.getByTestId("shell-language");
      expect((await language.boundingBox())?.height).toBeGreaterThanOrEqual(48);
      await page.keyboard.press("Tab");
      await expect(page.locator(".cd-skip")).toBeFocused();
      await page.keyboard.press("Enter");
      await expect(page.locator("#shell-main")).toBeFocused();
      const choice = page.getByRole("button", { name: locale === "ar-EG" ? /٩:٣٠/ : /9:30/ });
      await choice.click();
      await expect(choice).toHaveAttribute("aria-pressed", "true");
      const overflow = () => page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      expect(await overflow()).toBeLessThanOrEqual(0);
      await page.addStyleTag({ content: "html { font-size: 200% !important; }" });
      await page.locator(".cd-page-top > div > p").evaluate((intro) => {
        const content = intro.textContent ?? "";
        intro.textContent = content + " " + content.split(" ").slice(0, Math.ceil(content.split(" ").length / 2)).join(" ");
      });
      expect(await overflow()).toBeLessThanOrEqual(0);
      await expect(choice).toHaveAttribute("aria-pressed", "true");
    });
  }
}
