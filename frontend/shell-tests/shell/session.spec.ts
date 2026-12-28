import { expect, test } from "../fixtures";

test("back/restore discards private overlays, drafts and local storage", async ({ page }) => {
  await page.goto("/?view=staff");
  await page.getByRole("button", { name: /Open visit.*Salma/ }).click();
  await page.getByRole("textbox", { name: "Visit note" }).fill("synthetic private marker");
  await page.evaluate(() => window.dispatchEvent(new PageTransitionEvent("pageshow", { persisted: true })));
  await expect(page.getByText("Session expired", { exact: true })).toBeVisible();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.getByText("Salma Adel")).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Reception" })).toBeFocused();
  await expect.poll(() => page.evaluate(() => Object.keys(localStorage))).toEqual(["caredesk.shell.locale"]);
});

test("sign out, session expiry and browser back clear protected content and move focus safely", async ({ page }) => {
  await page.goto("/?view=staff");
  await page.getByText("Sample controls", { exact: true }).click();
  for (const label of ["Sign out", "Expire session"]) {
    await page.getByRole("button", { name: label }).click();
    await expect(page.getByText("Session expired", { exact: true })).toBeVisible();
    await expect(page.getByText("Salma Adel")).toHaveCount(0);
    await expect(page.getByRole("heading", { name: "Reception" })).toBeFocused();
    await page.getByRole("button", { name: "Reset sample session" }).click();
    await expect(page.getByText("Salma Adel").first()).toBeVisible();
  }
  await page.evaluate(() => window.dispatchEvent(new PopStateEvent("popstate")));
  await expect(page.getByText("Session expired", { exact: true })).toBeVisible();
  await expect(page.getByText("Salma Adel")).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Reception" })).toBeFocused();
});
