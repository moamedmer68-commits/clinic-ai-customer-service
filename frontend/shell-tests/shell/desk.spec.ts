import { expect, test } from "../fixtures";

test("validation focuses the linked summary then Escape restores the launching row", async ({ page }) => {
  await page.goto("/?view=staff");
  const trigger = page.getByRole("button", { name: /Open visit.*Salma/ });
  await trigger.focus();
  await page.keyboard.press("Enter");
  const dialog = page.getByRole("dialog", { name: "Visit details" });
  await expect(dialog).toBeVisible();
  await dialog.getByRole("button", { name: "Save sample note" }).click();
  const error = dialog.getByRole("link", { name: /Correct this field/ });
  await expect(error).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(dialog.getByRole("textbox", { name: "Visit note" })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(trigger).toBeFocused();
});

test("removed row restores the next visible logical row", async ({ page }) => {
  await page.goto("/?view=staff");
  await page.getByRole("button", { name: /Open visit.*Salma/ }).click();
  await page.getByRole("button", { name: "Remove sample row" }).click();
  await expect(page.getByRole("button", { name: /Open visit.*Khaled/ })).toBeFocused();
});
