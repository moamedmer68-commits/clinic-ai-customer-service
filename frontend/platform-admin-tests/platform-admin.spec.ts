import { expect, test } from "@playwright/test";

test("reviews a bound decision using keyboard focus and handles a rejected self-approval", async ({ page }) => {
  const id = "be181f27-3d00-4bef-911c-1fa7c313de46";
  const path = "/api/v1/admin/platform/decisions";
  await page.route(path, route => route.fulfill({ json: { items: [{
    id, clinic_id: id, action: "suspend", state: "pending", before_status: "active", after_status: null,
    expected_revision: 2, after_revision: null, version: 1, reason_code: "policy",
    expires_at: "2027-01-01T00:00:00Z",
  }] } }));
  await page.route(path + "/" + id, route => {
    expect(route.request().headers()["if-match"]).toBe('"1"');
    expect(route.request().headers()["idempotency-key"]).toBeTruthy();
    expect(route.request().postDataJSON()).toEqual({ decision: "apply" });
    return route.fulfill({ status: 403, json: { error: { code: "self_approval_forbidden",
      message: "Another authorized reviewer must decide." } } });
  });
  await page.goto("/admin/platform/decisions?lang=en-EG");
  await page.getByRole("button", { name: "Apply", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Apply", exact: true })).toBeFocused();
  await page.getByRole("button", { name: "Confirm decision" }).click();
  await expect(page.getByRole("alert")).toContainText("Another authorized reviewer must decide.");
  await page.getByRole("button", { name: "العربية" }).click();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.getByRole("heading", { name: "قائمة القرارات" })).toBeVisible();
});
