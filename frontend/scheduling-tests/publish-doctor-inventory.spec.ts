import { expect, test, type Page } from "@playwright/test";
import axe from "axe-core";

const labels = (en: string, ar: string) => ({ en, ar });
const clinic = labels("Riverbank Clinic", "عيادة ضفة النيل");
const branch = labels("Garden City Branch", "فرع جاردن سيتي");
const doctor = labels("Dr. Mariam Hassan", "د. مريم حسن");
const service = labels("Follow-up visit", "زيارة متابعة");
const next = { key: "slot-a", id: "slot-a", doctor_id: "doctor-a", doctor_labels: doctor, starts_at: "2026-12-29T08:00:00Z",
  ends_at: "2026-12-29T08:30:00Z", tz: "Africa/Cairo", slot_version: 1, pricing_id: "price-a",
  price_version: 1, amount_minor: 42000, currency: "EGP", policy_version: 1 };
const scope = "/api/v1/clinics/clinic-a/branches/branch-a";

async function mockStaff(page: Page) {
  await page.route("**/api/v1/auth/login", route => route.fulfill({ json: {
    status: "authenticated", user: { id: "staff-a", display_name: "Scheduler" }, session: { mfa_verified: true }, csrf_token: "local-csrf",
  } }));
  await page.route("**/api/v1/me/workplaces?*", route => route.fulfill({ json: {
    items: [{ clinic_id: "clinic-a", branch_id: "branch-a", clinic_label: clinic, branch_label: branch, role_codes: ["clinic_manager"] }],
  } }));
}

async function signIn(page: Page) {
  await page.getByLabel("Email").fill("scheduler@example.test");
  await page.locator('input[name="password"]').fill("Synthetic test password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("button", { name: /Riverbank Clinic/ }).click();
}

async function scan(page: Page) {
  await page.addScriptTag({ content: axe.source });
  const result = await page.evaluate(async () => {
    const engine = (window as unknown as { axe: typeof axe }).axe;
    return engine.run({ runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } });
  });
  expect(result.violations.map(item => item.id)).toEqual([]);
}

test("public Arabic slot selection stays advisory and fits a 320px touch viewport", async ({ page }, info) => {
  await page.setViewportSize({ width: 320, height: 800 });
  let requests = 0;
  await page.route(`**${scope}/slots?*`, async route => {
    requests += 1;
    await route.fulfill({ json: { items: [next], branch_labels: branch, service_labels: service } });
  });
  await page.goto("/book/service-a?clinic=clinic-a&branch=branch-a&date=2026-12-29&lang=ar-EG");
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.getByText(branch.ar, { exact: true })).toBeVisible();
  const readsBeforeSelection = requests;
  const slot = page.getByRole("radio").first();
  await slot.focus();
  await page.keyboard.press("Space");
  await expect(slot).toBeChecked();
  await expect(page.getByText("اختيار الموعد لا يحجزه.", { exact: true })).toBeVisible();
  expect(requests).toBe(readsBeforeSelection);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  await scan(page);
  await page.screenshot({ path: info.outputPath("slots-ar-EG-320.png"), fullPage: true });
});

test("staff closes a branch only after reviewing current impact, then can reopen it", async ({ page }, info) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  let commits = 0;
  let reopen = 0;
  let closed = false;
  const exception = {
    id: "closure-a", kind: "emergency", starts_at: "2026-12-29T08:00:00Z", ends_at: "2026-12-29T10:00:00Z",
    reason_code: "emergency", reopened_at: null, cases: [{ id: "case-a", visit_status: "checked_in", owner_id: "staff-a", required_action: "contact" }],
  };
  await mockStaff(page);
  await page.route(`**${scope}/hours`, route => route.fulfill({ json: {
    revision: 1, zone: "Africa/Cairo", branch_labels: branch,
    assignments: [{ id: "assignment-a", doctor_id: "doctor-a", labels: doctor, rules: [] }],
  } }));
  await page.route(`**${scope}/exceptions/preview`, route => route.fulfill({ json: {
    preview_id: "preview-a", affected_count: 1, revision: 1, counts: { checked_in: 1 },
  } }));
  await page.route(`**${scope}/exceptions`, async route => {
    if (route.request().method() === "GET") {
      await route.fulfill({ json: { items: closed ? [exception] : [], revision: closed ? 2 : 1 } });
      return;
    }
    expect(route.request().headers()["x-csrf-token"]).toEqual("local-csrf");
    expect(route.request().headers()["idempotency-key"]).toBeTruthy();
    expect(route.request().headers()["if-match"]).toEqual('"1"');
    commits += 1;
    closed = true;
    await route.fulfill({ json: { ...exception, revision: 2 } });
  });
  await page.route(`**${scope}/exceptions/closure-a/reopen`, async route => {
    reopen += 1;
    closed = false;
    await route.fulfill({ json: { ...exception, reopened_at: "2026-12-29T09:00:00Z", revision: 3 } });
  });
  await page.goto("/work/closures?lang=en-EG");
  await signIn(page);
  await page.getByLabel("Starts (local)").fill("2026-12-29T10:00");
  await page.getByLabel("Ends (local)").fill("2026-12-29T12:00");
  await page.getByRole("button", { name: "Review closure" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  await expect(dialog.getByText("1", { exact: true }).first()).toBeVisible();
  expect(commits).toBe(0);
  await scan(page);
  await page.screenshot({ path: info.outputPath("closure-review-en-EG-1280.png"), fullPage: true });
  await dialog.getByRole("button", { name: "Close branch" }).click();
  await expect(page.getByText("Checked in", { exact: true }).last()).toBeVisible();
  expect(commits).toBe(1);
  await page.getByRole("button", { name: "Review reopening" }).click();
  expect(reopen).toBe(0);
  await dialog.getByRole("button", { name: "Reopen future inventory" }).click();
  await expect.poll(() => reopen).toBe(1);
});

test("hours publish uses ISO weekday and a Cairo fold requires an explicit offset", async ({ page }, info) => {
  await page.setViewportSize({ width: 768, height: 900 });
  await mockStaff(page);
  let saves = 0;
  let previews = 0;
  await page.route(`**${scope}/hours`, async route => {
    if (route.request().method() === "PUT") {
      const input = route.request().postDataJSON();
      expect(input.rules[0].weekday).toBe(1);
      expect(input.zone).toBe("Africa/Cairo");
      expect(route.request().headers()["if-match"]).toBe('"1"');
      saves += 1;
      await route.fulfill({ json: { revision: 2 } });
      return;
    }
    await route.fulfill({ json: {
      revision: 1, zone: "Africa/Cairo", branch_labels: branch,
      assignments: [{ id: "assignment-a", doctor_id: "doctor-a", labels: doctor, rules: [] }],
    } });
  });
  await page.route(`**${scope}/exceptions`, route => route.fulfill({ json: { items: [], revision: 2 } }));
  await page.route(`**${scope}/exceptions/preview`, async route => {
    previews += 1;
    if (previews === 1) {
      await route.fulfill({ status: 422, json: { error: { code: "ambiguous_time", field: "starts_local", offsets: ["+02:00", "+03:00"] } } });
      return;
    }
    expect(route.request().postDataJSON().starts_offset).toBe("+03:00");
    await route.fulfill({ json: { preview_id: "preview-a", affected_count: 0, revision: 2, counts: {} } });
  });
  await page.goto("/work/hours?lang=en-EG");
  await signIn(page);
  await page.getByRole("button", { name: "Add working period" }).click();
  await page.getByRole("button", { name: "Publish working hours" }).click();
  await expect(page.getByText("Working hours published.")).toBeVisible();
  await page.getByLabel("Starts (local)").fill("2026-10-29T23:30");
  await page.getByLabel("Ends (local)").fill("2026-10-30T01:00");
  await page.getByRole("button", { name: "Review change" }).click();
  await expect(page.getByText("This local time occurs twice. Choose its UTC offset.")).toBeVisible();
  await page.getByRole("button", { name: "العربية" }).click();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.locator('input[name="starts_local"]')).toHaveValue("2026-10-29T23:30");
  expect(saves).toBe(1);
  expect(previews).toBe(1);
  await page.locator('select[name="starts_offset"]').selectOption("+03:00");
  await page.getByRole("button", { name: "مراجعة التغيير" }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await expect(page.getByRole("button", { name: "إلغاء" })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("button", { name: "مراجعة التغيير" })).toBeFocused();
  await page.emulateMedia({ forcedColors: "active", reducedMotion: "reduce" });
  await page.addStyleTag({ content: "html { font-size: 200% }" });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(768);
  await page.emulateMedia({ forcedColors: "none" });
  await scan(page);
  await page.screenshot({ path: info.outputPath("hours-ar-EG-768.png"), fullPage: true });
});
