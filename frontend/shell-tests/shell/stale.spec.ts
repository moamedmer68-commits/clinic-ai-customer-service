import { expect, test } from "../fixtures";

for (const action of ["Delay response", "Delay error"]) {
  test(`${action} does not cross A → B → A generations`, async ({ page }) => {
    await page.goto("/?view=staff");
    await expect(page.getByText("Salma Adel").first()).toBeVisible();
    await page.getByText("Sample controls", { exact: true }).click();
    await page.getByRole("button", { name: action }).click();
    await expect(page.getByText("Loading…")).toBeVisible();
    await page.getByLabel("Current branch").selectOption("b");
    await expect(page.getByRole("heading", { name: "Reception" })).toBeFocused();
    await expect(page.getByText("Salma Adel")).toHaveCount(0);
    await page.getByRole("button", { name: "Retry" }).click();
    await expect(page.getByText("Omar Hassan").first()).toBeVisible();
    await page.getByLabel("Current branch").selectOption("a");
    await expect(page.getByText("Omar Hassan")).toHaveCount(0);
    await expect(page.getByText("Salma Adel").first()).toBeVisible();
    await page.getByRole("button", { name: "Withdraw access" }).click();
    await expect(page.getByText("Salma Adel")).toHaveCount(0);
    await expect(page.getByText("Unavailable", { exact: true })).toBeVisible();
  });
}

test("authorization error presentation hides private content and unknown errors use safe copy", async ({ page }) => {
  await page.goto("/?view=staff");
  await page.getByText("Sample controls", { exact: true }).click();
  for (const [code, expected] of [
    ["validation_error", "Correct this field"], ["unauthorized", "Session expired"], ["denied", "Unavailable"],
    ["not_found", "Unavailable"], ["scope_changed", "Workspace changed"], ["unavailable", "Couldn't load results"],
    ["audit_unavailable", "Couldn't load results"], ["unknown", "Couldn't load results"], ["missing", "Unavailable"],
  ]) {
    await page.getByLabel("Response examples").selectOption(code);
    await expect(page.getByRole("status").getByText(expected)).toBeVisible();
    await expect(page.getByText("Salma Adel")).toHaveCount(0);
    await page.getByRole("button", { name: ["unauthorized", "denied", "not_found", "missing"].includes(code) ? "Reset sample session" : "Retry" }).click();
    await expect(page.getByText("Salma Adel").first()).toBeVisible();
  }
});
