import { expect, test } from "@playwright/test";

test("shows the exact busy fields and requires consent before requesting an offline channel", async ({ page }) => {
  const clinic = "be181f27-3d00-4bef-911c-1fa7c313de46";
  const branch = "be181f27-3d00-4bef-911c-1fa7c313de47";
  const path = "/api/v1/clinics/" + clinic + "/integrations";
  await page.route("/api/v1/integrations/workplaces", route => route.fulfill({ json: { items: [{
    clinic_id: clinic, branch_id: branch, name_ar: "عيادة", name_en: "Clinic", branch_ar: "فرع", branch_en: "Branch",
  }] } }));
  await page.route(path, route => {
    if (route.request().method() === "GET") return route.fulfill({ json: { items: [] } });
    expect(route.request().postDataJSON()).toEqual({ branch_id: branch, consent_revision: 1, approved_fields_only: true });
    expect(route.request().headers()["idempotency-key"]).toBeTruthy();
    return route.fulfill({ status: 201, json: { id: branch, revision: 1, status: "pending",
      expires_at: "2027-01-01T00:00:00Z" } });
  });
  await page.goto("/work/integrations?lang=en-EG");
  await expect(page.getByRole("listitem", { name: "" })).toHaveCount(3);
  await expect(page.getByRole("button", { name: "Request approval" })).toBeDisabled();
  await page.getByLabel("I agree to share only these fields for this trial").check();
  await page.getByRole("button", { name: "Request approval" }).click();
  await expect(page.getByRole("status")).toHaveText("Connection updated.");
  await expect(page.getByText(/Awaiting independent approval/)).toBeVisible();
  await page.getByRole("button", { name: "العربية" }).click();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.getByRole("heading", { name: "اتصال التقويم" })).toBeVisible();
});
