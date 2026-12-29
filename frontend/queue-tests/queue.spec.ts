import { expect, test, type Page } from "@playwright/test";
import axe from "axe-core";

const clinic = "10000000-0000-0000-0000-000000000001";
const branch = "20000000-0000-0000-0000-000000000002";
const service = "30000000-0000-0000-0000-000000000003";
const context = `clinic=${clinic}&branch=${branch}`;
const base = `/api/v1/clinics/${clinic}/branches/${branch}`;

async function checkScreen(page: Page, direction: string) {
  await expect(page.locator("html")).toHaveAttribute("dir", direction);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 4)).toBe(true);
  await page.addScriptTag({ content: axe.source });
  const failures = await page.evaluate(async () => {
    const run = await window.axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"] } });
    return run.violations.map(({id, impact}) => ({id, impact}));
  });
  expect(failures).toEqual([]);
}

test("Arabic mobile private turn clears on disconnect, rechecks on return, and scales at 200% zoom", async ({page}, info) => {
  await page.setViewportSize({ width: 320, height: 740 });
  let response = 200;
  let status = "waiting";
  await page.route("**/api/v1/me/queue/CD-QUEUE00001", (route) => route.fulfill({
    status: response,
    json: { number: 7, people_ahead: status === "waiting" ? 2 : null, status, as_of: "2026-12-30T09:00:00Z" },
  }));
  await page.goto("/visits/CD-QUEUE00001/queue?lang=ar-EG");
  await expect(page.getByRole("heading", { name: "دورك الآن" })).toBeVisible();
  await expect(page.getByText("عدد اللي قبلك")).toBeVisible();
  await expect(page.getByText("تقدير الانتظار مش متاح")).toBeVisible();
  await checkScreen(page, "rtl");
  await page.screenshot({path: info.outputPath("live-turn-ar-320.png"), fullPage: true});

  // Verify 200% text scaling does not introduce horizontal overflow on 320px viewport.
  await page.addStyleTag({ content: "html { font-size: 200% !important; }" });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 4)).toBe(true);
  await page.addStyleTag({ content: "html { font-size: 100% !important; }" });

  // Verify forced-colors mode retains clear structure and 0 axe violations.
  await page.emulateMedia({ forcedColors: "active" });
  await checkScreen(page, "rtl");
  await page.emulateMedia({ forcedColors: "none" });

  response = 503;
  await page.getByRole("button", { name: "تحديث" }).click();
  await expect(page.getByText("التحديثات اتقطعت")).toBeVisible();
  await expect(page.getByText("رقم دورك")).toHaveCount(0);
  response = 200;
  status = "called";
  await page.getByRole("button", { name: "تحديث" }).first().click();
  await expect(page.getByRole("heading", { name: "تم النداء" })).toBeVisible();
  response = 404;
  await page.getByRole("button", { name: "تحديث" }).click();
  await expect(page.getByText("رقم دورك")).toHaveCount(0);
});

test("English waiting-list review passes current terms without submitting an appointment", async ({page}, info) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  const waiting = { id: "40000000-0000-0000-0000-000000000004", version: 2, service_id: service,
    earliest: "2026-12-30T09:00:00Z", latest: "2026-12-30T12:00:00Z",
    offer_until: "2026-12-30T08:05:00Z", status: "offered" };
  await page.route(`**${base}/waitlist`, (route) => route.fulfill({json: {items: [waiting]}}));
  let decisions = 0;
  await page.route(`**${base}/waitlist/${waiting.id}/accept`, async (route) => {
    decisions++;
    expect(await route.request().headerValue("if-match")).toBe('"2"');
    await route.fulfill({json: {entry: {...waiting, status: "accepted"}, review: {
      slot_id: "slot-015", service_id: service, doctor_id: "doctor-015", slot_version: 2,
      starts_at: "2026-12-30T10:00:00Z", ends_at: "2026-12-30T10:15:00Z", tz: "Africa/Cairo",
      pricing_id: "price-015", price_version: 1, amount_minor: 30000, currency: "EGP", policy_version: 1,
      clinic_labels: {ar: "عيادة النيل", en: "Nile Clinic"},
      branch_labels: {ar: "المعادي", en: "Maadi"},
      doctor_labels: {ar: "د. مريم", en: "Dr Mariam"},
      service_labels: {ar: "كشف", en: "Clinic visit"},
    }}});
  });
  await page.goto(`/me/waiting?${context}&service=${service}&lang=en-EG`);
  await expect(page.getByText("Offer available")).toBeVisible();
  await expect(page.getByText("Accepting an offer opens booking review")).toBeVisible();
  await checkScreen(page, "ltr");
  await page.screenshot({path: info.outputPath("waiting-offer-en-1280.png"), fullPage: true});
  await page.getByRole("button", {name: "Review appointment"}).click();
  await expect(page).toHaveURL(/\/book\/review\?lang=en-EG$/);
  expect(decisions).toBe(1);
  expect(await page.evaluate(() => JSON.parse(sessionStorage.getItem("caredesk_guest_selection") ?? "{}").slotId)).toBe("slot-015");
});

test("English notification inbox and preferences retain verified quiet hours and generic copy", async ({page}, info) => {
  await page.setViewportSize({width: 768, height: 900});
  let notice = {
    id: "50000000-0000-0000-0000-000000000005", version: 1, channel: "in_app",
    template: "queue_delay", status: "delivered", attempts: 0, read_at: null as string | null,
    deliver_at: "2026-12-30T08:30:00Z",
  };
  let preference = {purpose: "reminders", channel: "email", enabled: true, verified: true,
    locale: "en-EG", quiet_hours: {start: "22:00", end: "07:00"}, version: 1};
  await page.route("**/api/v1/me/notifications", (route) => route.fulfill({json: {items: [notice]}}));
  await page.route(`**/api/v1/me/notifications/${notice.id}/read`, async (route) => {
    expect(await route.request().headerValue("if-match")).toBe('"1"');
    notice = {...notice, read_at: "2026-12-30T08:35:00Z", version: 2};
    await route.fulfill({json: notice});
  });
  await page.route("**/api/v1/me/notification-preferences", async (route) => {
    if (route.request().method() === "PUT") {
      expect(await route.request().headerValue("if-match")).toBe('"1"');
      const body = route.request().postDataJSON();
      expect(body).toMatchObject({enabled: false, quiet_start: "22:00", quiet_end: "07:00"});
      preference = {...preference, enabled: body.enabled, version: 2};
      await route.fulfill({json: preference});
    } else {
      await route.fulfill({json: {items: [preference]}});
    }
  });
  await page.goto("/me/notifications?lang=en-EG");
  await expect(page.getByText("External notices use generic text")).toBeVisible();
  await expect(page.getByText("The desk posted a delay update")).toBeVisible();
  await page.getByRole("button", {name: /Mark as read/}).click();
  await expect(page.getByText("Read", {exact: true})).toBeVisible();
  await expect(page.getByRole("checkbox", {name: "Receive notifications"})).toBeChecked();
  await page.getByRole("checkbox", {name: "Receive notifications"}).uncheck();
  await page.getByRole("button", {name: "Save preferences"}).click();
  await expect(page.getByText("Preferences saved")).toBeVisible();
  await checkScreen(page, "ltr");
  await page.screenshot({path: info.outputPath("notification-preferences-en-768.png"), fullPage: true});
});

test("Arabic staff queue desk surfaces opaque tokens and exhausted delivery status", async ({page}, info) => {
  await page.setViewportSize({width: 1280, height: 900});
  await page.route(`**${base}/queue/events`, (route) => route.fulfill({
    json: {
      as_of: "2026-12-30T09:10:00Z",
      items: [
        {id: "60000000-0000-0000-0000-000000000001", version: 2, number: 1, status: "called", delay_minutes: 0},
        {id: "60000000-0000-0000-0000-000000000002", version: 3, number: 2, status: "waiting", delay_minutes: 15},
      ],
    },
  }));
  await page.route(`**${base}/queue-notifications`, (route) => route.fulfill({
    json: {
      items: [
        {
          id: "70000000-0000-0000-0000-000000000001", version: 3, purpose: "clinic_updates", channel: "sms",
          template: "queue_delay", status: "exhausted", attempts: 1, reason: "unconfirmed_delivery",
          read_at: null, deliver_at: "2026-12-30T09:05:00Z",
        },
        {
          id: "70000000-0000-0000-0000-000000000002", version: 1, purpose: "credentials", channel: "in_app",
          template: "credential_expiry", status: "delivered", attempts: 0, reason: null,
          read_at: null, deliver_at: "2026-12-30T08:00:00Z",
        },
      ],
    },
  }));
  await page.goto(`/work/queue/updates?${context}&lang=ar-EG`);
  await expect(page.getByRole("heading", {name: "تحديثات الانتظار"})).toBeVisible();
  await expect(page.getByText("انتهت المحاولات")).toBeVisible();
  await expect(page.getByText("المحاولة السابقة غير مؤكدة")).toBeVisible();
  await expect(page.getByText("فيه اعتماد قرب ميعاد تجديده")).toBeVisible();
  await checkScreen(page, "rtl");
  await page.screenshot({path: info.outputPath("staff-deliveries-ar-1280.png"), fullPage: true});
});
