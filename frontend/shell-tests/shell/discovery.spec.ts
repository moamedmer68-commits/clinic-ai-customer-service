import { expect, test } from "../fixtures";

test("calendar mirrors arrow navigation and equivalent list retains choice", async ({ page }) => {
  await page.goto("/?lang=ar-EG");
  await page.getByRole("button", { name: /٩:٣٠/ }).focus();
  await page.keyboard.press("ArrowLeft");
  const next = page.getByRole("button", { name: /١٠:٠٠/ });
  await expect(next).toBeFocused();
  await next.press("Enter");
  await page.getByRole("button", { name: "قائمة المواعيد" }).click();
  await expect(next).toHaveAttribute("aria-pressed", "true");
});

test("return to results retains the specialty filter", async ({ page }) => {
  await page.goto("/?view=public");
  await page.getByRole("button", { name: "Dermatology", exact: true }).click();
  await page.getByRole("button", { name: "Choose a time" }).click();
  await expect(page.getByRole("heading", { name: "Dr. Omar Nour" })).toBeVisible();
  await page.getByRole("button", { name: "Find a doctor" }).last().click();
  await expect(page.getByLabel("Search by specialty")).toHaveValue("Dermatology");
});
