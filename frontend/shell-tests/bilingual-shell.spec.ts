import { expect, test } from "./fixtures";

test("language switching twice preserves the selected time, expiry, scroll and focus without submitting", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 800 });
  await page.goto("/?lang=ar-EG");
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await page.getByRole("button", { name: /٩:٣٠/ }).click();
  await expect(page.getByText(/٨:١٢/)).toBeVisible();
  const toggle = page.getByTestId("shell-language");
  await toggle.focus();
  await page.keyboard.press("Enter");
  await expect(page.locator("html")).toHaveAttribute("lang", "en-EG");
  await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
  await expect(toggle).toBeFocused();
  await expect(page.getByRole("button", { name: /9:30/ })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByText(/8:12/)).toBeVisible();
  await page.keyboard.press("Enter");
  await expect(page.locator("html")).toHaveAttribute("lang", "ar-EG");
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(toggle).toBeFocused();
  await expect(page.getByRole("button", { name: /٩:٣٠/ })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByTestId("intent-count")).toHaveText("0");
});

test("confirmation waits for matching status and duplicate activation is ignored", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /9:30/ }).click();
  await page.getByText("Sample controls", { exact: true }).click();
  await page.getByLabel("Confirmation response").selectOption("wrong");
  await page.getByRole("button", { name: "Confirm sample visit" }).dblclick();
  await expect(page.getByText("Confirmation outcome unknown")).toBeVisible();
  await expect(page.getByTestId("intent-count")).toHaveText("1");
  await page.getByTestId("shell-language").click();
  await page.getByRole("button", { name: "تحقّق من الحالة" }).click();
  await expect(page.getByRole("heading", { name: "إيصال تجريبي مؤكد" })).toBeVisible();
});

test("timeout and locale change while pending require explicit status lookup without replay", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /9:30/ }).click();
  await page.getByText("Sample controls", { exact: true }).click();
  await page.getByLabel("Confirmation response").selectOption("timeout");
  await page.getByRole("button", { name: "Confirm sample visit" }).click();
  await expect(page.locator('[data-state="pending"]')).toBeVisible();
  await page.getByTestId("shell-language").click();
  await expect(page.locator('[data-state="unknown"]')).toBeVisible();
  await expect(page.getByTestId("intent-count")).toHaveText("1");
  await page.getByRole("button", { name: "تحقّق من الحالة" }).click();
  await expect(page.getByRole("heading", { name: "إيصال تجريبي مؤكد" })).toBeVisible();
  await expect(page.getByTestId("intent-count")).toHaveText("1");
});

test("changed terms require re-review and unavailable fee blocks confirmation", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /9:30/ }).click();
  await page.getByText("Sample controls", { exact: true }).click();
  await page.getByLabel("Unavailable fee").check();
  await expect(page.getByRole("button", { name: "Confirm sample visit" })).toBeDisabled();
  await page.getByLabel("Unavailable fee").uncheck();
  await page.getByLabel("Confirmation response").selectOption("newTerms");
  await page.getByRole("button", { name: "Confirm sample visit" }).click();
  await expect(page.getByText(/Updated terms/)).toBeVisible();
  await expect(page.getByText(/475/)).toBeVisible();
  await page.getByRole("button", { name: "Confirm sample visit" }).click();
  await expect(page.getByRole("heading", { name: "Verified sample receipt" })).toBeVisible();
  await expect(page.getByTestId("intent-count")).toHaveText("2");
});
