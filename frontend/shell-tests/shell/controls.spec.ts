import { expect, test } from "../fixtures";

test("sample password and telephone controls have accessible labels and no storage side effects", async ({ page }) => {
  await page.goto("/");
  await page.getByText("Sample controls", { exact: true }).click();
  const phone = page.getByRole("textbox", { name: "Sample phone" });
  await expect(phone).toHaveAttribute("inputmode", "tel");
  const password = page.getByLabel("Sample password");
  await password.fill("synthetic-only");
  const toggle = page.getByRole("button", { name: "Show password" });
  await toggle.focus();
  await toggle.press("Space");
  await expect(password).toHaveAttribute("type", "text");
  await expect(toggle).toHaveAttribute("aria-pressed", "true");
  await expect(toggle).toBeFocused();
  expect(await page.evaluate(() => JSON.stringify(localStorage))).not.toContain("synthetic-only");
});
