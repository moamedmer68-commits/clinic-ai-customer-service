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

test("creates a purpose-bound audit export and offers one download", async ({ page }) => {
  const root = "/api/v1/admin/platform/audit";
  const id = "655dad99-c827-4716-bf2c-6c76cfcf7bdb";
  await page.route(root, route => route.fulfill({ json: { items: [] } }));
  await page.route(root + "/exports", route => {
    expect(route.request().postDataJSON()).toEqual({ purpose: "decision_review" });
    expect(route.request().headers()["idempotency-key"]).toBeTruthy();
    return route.fulfill({ json: { id, purpose: "decision_review", expires_at: "2027-01-01T00:00:00Z" } });
  });
  await page.route(root + "/exports/" + id + "/download", route =>
    route.fulfill({ json: { purpose: "decision_review", items: [{ action: "decide", result: "allow" }] } }));
  await page.goto("/admin/platform/audit?lang=en-EG");
  await page.getByRole("button", { name: "Prepare export" }).click();
  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download once" }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("caredesk-platform-audit.json");
  await expect(page.getByText("Audit exported.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Download once" })).toHaveCount(0);
});
