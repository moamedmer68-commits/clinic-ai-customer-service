import { expect, test } from "@playwright/test";

test("submits a verified rating for moderation in Arabic", async ({ page }) => {
  const visit = "be181f27-3d00-4bef-911c-1fa7c313de46";
  const clinic = "be181f27-3d00-4bef-911c-1fa7c313de47";
  const branch = "be181f27-3d00-4bef-911c-1fa7c313de48";
  await page.route("/api/v1/visits/" + visit, route =>
    route.fulfill({ json: { id: visit, clinic_id: clinic, branch_id: branch, status: "completed" } }));
  await page.route("/api/v1/clinics/" + clinic + "/branches/" + branch + "/appointments/" + visit + "/review", route => {
    expect(route.request().postDataJSON()).toEqual({ stars: 4, comment: "ملاحظة خاصة" });
    return route.fulfill({ status: 201, json: { status: "pending" } });
  });
  await page.goto("/visits/" + visit + "/review?lang=ar-EG");
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await page.getByLabel("التقييم").selectOption("4");
  await page.getByLabel("تعليق خاص للمراجع").fill("ملاحظة خاصة");
  await page.getByRole("button", { name: "أرسل التقييم" }).click();
  await expect(page.getByRole("status")).toHaveText("التقييم اتبعت للمراجعة.");
});
