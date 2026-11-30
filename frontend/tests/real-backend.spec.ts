import { test, expect } from "@playwright/test";

// Opt-in only: use the isolated local demo server and synthetic accounts.
test("real backend: both demo accounts authenticate and sign out", async ({ page }) => {
  const accounts = [
    { email: process.env.CAREDESK_DEMO_EMAIL_1, password: process.env.CAREDESK_DEMO_PASSWORD_1, name: "Demo" },
    { email: process.env.CAREDESK_DEMO_EMAIL_2, password: process.env.CAREDESK_DEMO_PASSWORD_2, name: "Demo" },
  ];
  test.skip(accounts.some(a => !a.email || !a.password), "Synthetic demo credentials not configured");
  const ids: string[] = [];
  for (const account of accounts) {
    await page.goto("/");
    await page.getByLabel("Email address").fill(account.email!);
    await page.getByLabel("Password", { exact: true }).fill(account.password!);
    const response = page.waitForResponse(r => r.url().endsWith("/api/patients/login"));
    await page.getByRole("button", { name: "Sign in to CareDesk" }).click();
    expect((await response).status()).toBe(200);
    await expect(page.getByRole("heading", { name: "Welcome, " + account.name })).toBeVisible();
    const token = await page.evaluate(() => sessionStorage.getItem("caredesk.patient.token"));
    expect(token).toBeTruthy();
    const me = await page.request.get("/api/patients/me", { headers: { Authorization: "Bearer " + token } });
    expect(me.status()).toBe(200);
    ids.push((await me.json()).patient.patient_id);
    const logout = page.waitForResponse(r => r.url().endsWith("/api/patients/logout"));
    await page.getByRole("button", { name: "Sign out" }).click();
    expect((await logout).status()).toBe(200);
    await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
    const revoked = await page.request.get("/api/patients/me", { headers: { Authorization: "Bearer " + token } });
    expect(revoked.status()).toBe(401);
  }
  expect(ids[0]).not.toBe(ids[1]);
});
