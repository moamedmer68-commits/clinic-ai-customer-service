import { expect, test } from "../fixtures";

test("dialog validation has a single focused summary, a linked error and keyboard containment", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto("/?view=staff");
  await page.getByRole("button", { name: /Open visit.*Salma/ }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: "Save sample note" }).click();
  await expect(dialog.getByRole("link")).toBeFocused();
  await expect(dialog.getByRole("alert")).toHaveCount(0);
  await expect(dialog.getByRole("textbox")).toHaveAttribute("aria-invalid", "true");
  await expect(dialog.getByRole("textbox")).toHaveAccessibleDescription(/Enter a sample note/);
  for (let step = 0; step < 6; step++) {
    await page.keyboard.press("Tab");
    await expect.poll(() => page.evaluate(() => document.activeElement === document.body ||
      Boolean(document.activeElement?.closest("dialog[open]")))).toBe(true);
  }
});
