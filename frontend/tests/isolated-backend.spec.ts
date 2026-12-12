import { test, expect } from "@playwright/test";
import { randomUUID } from "node:crypto";

test("isolated backend: registration, patient isolation, logout and login", async ({ page }) => {
  test.skip(process.env.CAREDESK_ISOLATED_BROWSER_TEST !== "1", "Run via isolated backend verification script");
  const password = "Synthetic-" + randomUUID();
  const email = "demo-" + randomUUID() + "@example.test";
  const register = async (address: string) => {
    await page.goto("/");
    await page.getByRole("button", { name: "Create account", exact: true }).first().click();
    await page.getByLabel("Full name").fill("Synthetic Patient");
    await page.getByLabel("Email address").fill(address);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page.getByLabel("Confirm password").fill(password);
    const response = page.waitForResponse(r => r.url().endsWith("/api/patients/register"));
    await page.getByRole("button", { name: "Create my account" }).click();
    expect((await response).status()).toBe(201);
    await expect(page.getByRole("heading", { name: "Welcome, Synthetic" })).toBeVisible();
    const token = await page.evaluate(() => sessionStorage.getItem("caredesk.patient.token"));
    expect(token).toBeTruthy();
    const me = await page.request.get("/api/patients/me", {headers: {Authorization: "Bearer " + token}});
    expect(me.status()).toBe(200);
    return {token, id: (await me.json()).patient.patient_id};
  };
  const first = await register(email);
  await page.getByRole("button", {name:"Sign out"}).click();
  await expect(page.getByRole("heading", {name:"Welcome back"})).toBeVisible();
  expect((await page.request.get("/api/patients/me", {headers:{Authorization:"Bearer "+first.token}})).status()).toBe(401);
  const second = await register("demo-" + randomUUID() + "@example.test");
  expect(first.id).not.toBe(second.id);
  const foreign = await page.request.post("/api/patient/execute", {
    headers:{Authorization:"Bearer "+second.token},
    data:{id_number:Number(first.id), messages:"Synthetic isolation check"}
  });
  expect(foreign.status()).toBe(403);
  await page.getByRole("button",{name:"Sign out"}).click();
  await expect(page.getByRole("heading",{name:"Welcome back"})).toBeVisible();
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password",{exact:true}).fill(password);
  await page.getByRole("button",{name:"Sign in to CareDesk"}).click();
  await expect(page.getByRole("heading",{name:"Welcome, Synthetic"})).toBeVisible();
  const token = await page.evaluate(() => sessionStorage.getItem("caredesk.patient.token"));
  const me = await page.request.get("/api/patients/me",{headers:{Authorization:"Bearer "+token}});
  expect(me.status()).toBe(200);
  expect((await me.json()).patient.patient_id).toBe(first.id);
  await page.getByRole("button",{name:"Sign out"}).click();
});
