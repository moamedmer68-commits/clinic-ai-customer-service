import { expect, test } from "@playwright/test";

test("shows bilingual quote, allowances and explicit trial consent", async ({ page }) => {
  const id = "be181f27-3d00-4bef-911c-1fa7c313de46";
  const clinic = "/api/v1/clinics/" + id;
  const limits = { branches: 2, doctors: 5, staff_seats: 10, ai_conversations: 0 };
  const plan = { code: "basic", revision: 1, amount_minor: 20000, limits };
  let state = "free";
  let advances = 0;

  await page.route("/api/v1/subscriptions/workplaces", route => route.fulfill({
    json: { items: [{ id, name_en: "Test Clinic", name_ar: "عيادة الاختبار" }] },
  }));
  await page.route("/api/v1/plans", route => route.fulfill({ json: { plans: [plan], currency: "EGP" } }));
  await page.route(clinic + "/usage", route => route.fulfill({ json: {
    metrics: { branches: { used: 1, reserved: 0, limit: 2, remaining: 1, warning_percent: 0 } },
  } }));
  await page.route(clinic + "/subscription", route => route.fulfill({ json: {
    state, plan_code: state === "free" ? "free" : "basic", version: state === "free" ? 1 : 2,
    period_end: null, cancel_at_end: false, next_plan_code: null,
  } }));
  await page.route(clinic + "/subscription/export", route => route.fulfill({ json: { currency: "EGP", invoices: [] } }));
  await page.route(clinic + "/subscription/preview", async route => {
    expect(route.request().postDataJSON()).toEqual({ plan_code: "basic", trial: true, renewal_opt_in: false });
    await route.fulfill({ json: { id, version: 1, plan_code: "basic", amount_minor: 0, currency: "EGP",
      effective_at: "2026-12-30T00:00:00Z", next_charge_at: null, next_charge_minor: null, limits } });
  });
  await page.route(clinic + "/subscription/change", async route => {
    expect(route.request().headers()["if-match"]).toBe('"1"');
    expect(route.request().headers()["idempotency-key"]).toBeTruthy();
    expect(route.request().postDataJSON()).toEqual({ quote_id: id, agreed_to_terms: true });
    advances++;
    state = "trial";
    await route.fulfill({ json: { version: 2, status: "trial" } });
  });

  await page.setViewportSize({ width: 320, height: 760 });
  await page.goto("/work/subscription?lang=en-EG");
  await page.getByLabel("Start a 14-day trial").check();
  await page.getByRole("button", { name: "Preview quote" }).click();
  await expect(page.getByRole("heading", { name: "Plan quote · Basic" })).toBeFocused();
  await expect(page.getByText("No automatic charge", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Confirm plan terms" })).toBeDisabled();
  await page.getByLabel("I agree to the quoted terms").check();
  await page.getByRole("button", { name: "Confirm plan terms" }).click();
  await expect(page.getByText("Subscription terms updated.")).toBeVisible();
  await page.getByRole("button", { name: "العربية" }).click();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.getByRole("heading", { name: "اشتراك العيادة" })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  expect(advances).toBe(1);
});
