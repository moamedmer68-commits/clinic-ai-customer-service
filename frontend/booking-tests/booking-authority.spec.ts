import { expect, test, type Page } from "@playwright/test";
import axe from "axe-core";

const CLINIC = { en: "Nile Care Clinic", ar: "عيادة رعاية النيل" };
const BRANCH = { en: "Maadi Branch", ar: "فرع المعادي" };
const DOCTOR = { en: "Dr. Sara Mansour", ar: "د. سارة منصور" };
const SERVICE = { en: "First visit", ar: "كشف أول" };

const SLOT_1 = {
  id: "slot-1",
  doctor_id: "doc-1",
  doctor_labels: DOCTOR,
  starts_at: "2026-12-30T07:00:00Z",
  ends_at: "2026-12-30T07:25:00Z",
  tz: "Africa/Cairo",
  slot_version: 1,
  pricing_id: "price-1",
  price_version: 1,
  amount_minor: 30000,
  currency: "EGP",
  policy_version: 1,
};

const SLOT_2 = {
  ...SLOT_1,
  id: "slot-2",
  starts_at: "2026-12-30T08:00:00Z",
  ends_at: "2026-12-30T08:25:00Z",
};

function makeReceipt(overrides: Record<string, unknown> = {}) {
  return {
    id: "appt-1",
    version: 1,
    status: "confirmed",
    public_reference: "CD-9091234567",
    clinic_id: "clinic-a",
    branch_id: "branch-a",
    slot_id: SLOT_1.id,
    doctor_id: SLOT_1.doctor_id,
    service_id: "svc-1",
    patient_id: "pat-1",
    clinic_patient_id: "cp-1",
    patient_name: "Ahmed Tarek",
    starts_at: SLOT_1.starts_at,
    ends_at: SLOT_1.ends_at,
    tz: "Africa/Cairo",
    pricing_id: SLOT_1.pricing_id,
    price_version: 1,
    amount_minor: 30000,
    currency: "EGP",
    policy_version: 1,
    current_clinic_policy_version: 1,
    source: "online",
    hold_expires_at: null,
    previous_id: null,
    successor_id: null,
    clinic_labels: CLINIC,
    branch_labels: BRANCH,
    doctor_labels: DOCTOR,
    service_labels: SERVICE,
    permitted_actions: ["reschedule", "cancel"],
    history: [{ sequence: 1, from_status: null, to_status: "confirmed", reason_code: "booking_confirmed", at: "2026-12-29T06:00:00Z" }],
    ...overrides,
  };
}

async function scanAxe(page: Page) {
  await page.addScriptTag({ content: axe.source });
  const result = await page.evaluate(async () => {
    const engine = (window as unknown as { axe: typeof axe }).axe;
    return engine.run({ runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } });
  });
  expect(result.violations.map((v) => v.id)).toEqual([]);
}

test("US1 Arabic RTL 320px review recovers lost response via X30 lookup without double booking", async ({ page }, info) => {
  await page.setViewportSize({ width: 320, height: 820 });
  let postAttempts = 0;
  const confirmed = makeReceipt();

  await page.addInitScript(({ slot, clinic, branch, doctor, service }) => {
    sessionStorage.setItem("caredesk_booking_review", JSON.stringify({
      clinicId: "clinic-a",
      branchId: "branch-a",
      serviceId: "svc-1",
      csrf: "csrf-booking-1",
      slot,
      clinicLabels: clinic,
      branchLabels: branch,
      doctorLabels: doctor,
      serviceLabels: service,
    }));
  }, { slot: SLOT_1, clinic: CLINIC, branch: BRANCH, doctor: DOCTOR, service: SERVICE });

  await page.route("**/api/v1/clinics/clinic-a/branches/branch-a/appointments", async (route) => {
    postAttempts += 1;
    await route.abort("connectionreset");
  });
  await page.route("**/api/v1/operations/lookup", async (route) => {
    expect(route.request().headers()["x-csrf-token"]).toBe("csrf-booking-1");
    await route.fulfill({ json: { operation: "booking_create", status_code: 201, resource_id: confirmed.id, receipt: confirmed } });
  });
  await page.route("**/api/v1/visits/appt-1", async (route) => {
    await route.fulfill({ json: confirmed });
  });

  await page.goto("/book/review?lang=ar-EG");
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.getByRole("heading", { name: "راجع بيانات الزيارة قبل التأكيد" })).toBeVisible();

  // Submitting without agreement shows inline accessible error and focuses checkbox.
  await page.getByRole("button", { name: "تأكيد الحجز" }).click();
  await expect(page.getByText("لازم توافق على بيانات الزيارة والشروط قبل المتابعة.")).toBeVisible();
  await expect(page.getByRole("checkbox")).toBeFocused();

  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "تأكيد الحجز" }).click();
  await expect.poll(() => postAttempts).toBe(1);
  await expect(page.getByText("الاتصال اتقطع؟ تقدر تتحقق هل الحجز اتأكد فعلاً قبل ما تعيد المحاولة.")).toBeVisible();

  await page.getByRole("button", { name: "تحقق من حالة الحجز" }).first().click();
  await expect(page.getByRole("heading", { name: "تم تأكيد الحجز" })).toBeVisible();
  await expect(page.getByText("CD-9091234567")).toBeVisible();
  expect(postAttempts).toBe(1);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  await scanAxe(page);
  await page.screenshot({ path: info.outputPath("booking-receipt-ar-EG-320.png"), fullPage: true });
});

test("US2 English 1280px move preserves original on conflict then commits successor cleanly", async ({ page }, info) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  const original = makeReceipt();
  const successor = makeReceipt({
    id: "appt-2",
    public_reference: "CD-9097654321",
    slot_id: SLOT_2.id,
    starts_at: SLOT_2.starts_at,
    ends_at: SLOT_2.ends_at,
    previous_id: "appt-1",
  });
  let moveCalls = 0;

  await page.addInitScript(() => sessionStorage.setItem("caredesk_csrf", "csrf-move-1"));
  await page.route("**/api/v1/visits/appt-1", (route) => route.fulfill({ json: original }));
  await page.route("**/api/v1/visits/appt-2", (route) => route.fulfill({ json: successor }));
  await page.route("**/api/v1/clinics/clinic-a/branches/branch-a/slots?*", (route) =>
    route.fulfill({ json: { items: [SLOT_1, SLOT_2], branch_labels: BRANCH, service_labels: SERVICE } }),
  );
  await page.route("**/api/v1/clinics/clinic-a/branches/branch-a/appointments/appt-1/reschedule", async (route) => {
    moveCalls += 1;
    expect(route.request().headers()["if-match"]).toBe('"1"');
    if (moveCalls === 1) {
      await route.fulfill({
        status: 409,
        json: { error: { code: "conflict", message: "This time is no longer available. Choose another time." } },
      });
      return;
    }
    await route.fulfill({ json: { replayed: false, status_code: 200, receipt: successor } });
  });

  await page.goto("/visits/appt-1/move?lang=en-EG");
  await expect(page.getByRole("heading", { name: "Move visit to a new time" })).toBeVisible();
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Confirm new time" }).click();
  await expect(page.getByText("Your original visit is still confirmed at its original price.")).toBeVisible();
  await scanAxe(page);
  await page.screenshot({ path: info.outputPath("booking-move-conflict-en-EG-1280.png"), fullPage: true });

  await page.getByRole("button", { name: "Confirm new time" }).click();
  await expect(page.getByRole("heading", { name: "Booking confirmed" })).toBeVisible();
  await expect(page.getByText("CD-9097654321")).toBeVisible();
});

test("US3 expired hold offers fresh terms and cancel policy change requires deliberate re-confirm with dialog focus", async ({ page }, info) => {
  await page.setViewportSize({ width: 768, height: 900 });
  const held = makeReceipt({
    status: "held",
    hold_expires_at: "2026-12-29T06:05:00Z",
    permitted_actions: ["confirm", "cancel"],
  });
  const freshConfirmed = makeReceipt({ amount_minor: 34000, policy_version: 2, current_clinic_policy_version: 2 });
  const cancelled = makeReceipt({
    status: "cancelled",
    version: 2,
    policy_version: 2,
    current_clinic_policy_version: 3,
    permitted_actions: [],
  });

  await page.addInitScript(({ slot, clinic, branch, doctor, service, hold }) => {
    sessionStorage.setItem("caredesk_csrf", "csrf-hold-1");
    sessionStorage.setItem("caredesk_booking_review", JSON.stringify({
      clinicId: "clinic-a",
      branchId: "branch-a",
      serviceId: "svc-1",
      csrf: "csrf-hold-1",
      slot,
      clinicLabels: clinic,
      branchLabels: branch,
      doctorLabels: doctor,
      serviceLabels: service,
      heldVisit: hold,
    }));
  }, { slot: SLOT_1, clinic: CLINIC, branch: BRANCH, doctor: DOCTOR, service: SERVICE, hold: held });

  await page.route("**/api/v1/clinics/clinic-a/branches/branch-a/appointments/appt-1/confirm", (route) =>
    route.fulfill({
      status: 410,
      json: {
        error: { code: "expired", message: "This hold expired." },
        current_terms: { ...SLOT_1, slot_id: SLOT_1.id, amount_minor: 34000, policy_version: 2 },
      },
    }),
  );
  await page.route("**/api/v1/clinics/clinic-a/branches/branch-a/appointments", (route) =>
    route.fulfill({ status: 201, json: { replayed: false, status_code: 201, receipt: freshConfirmed } }),
  );
  let cancelCalls = 0;
  await page.route("**/api/v1/clinics/clinic-a/branches/branch-a/appointments/appt-1/cancel", async (route) => {
    cancelCalls += 1;
    if (cancelCalls === 1) {
      await route.fulfill({
        status: 409,
        json: {
          error: { code: "terms_changed", message: "Visit terms changed." },
          current_terms: { policy_version: 3, cancellation_fee_minor: 0, free_before_start: true },
        },
      });
      return;
    }
    expect(route.request().postDataJSON().expected_policy_version).toBe(3);
    await route.fulfill({ json: { replayed: false, status_code: 200, receipt: cancelled } });
  });
  await page.route("**/api/v1/visits/appt-1", (route) => route.fulfill({ json: freshConfirmed }));

  await page.goto("/book/review?lang=en-EG");
  await expect(page.getByText("Temporary hold — not yet confirmed")).toBeVisible();
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Confirm held visit" }).click();
  await expect(page.getByText("Temporary hold expired")).toBeVisible();
  await expect(page.getByText("v2")).toBeVisible();

  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Confirm with updated terms" }).click();
  await expect(page.getByRole("heading", { name: "Booking confirmed" })).toBeVisible();

  await page.getByRole("button", { name: "Cancel visit" }).click();
  await page.getByRole("button", { name: "Review cancellation" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole("button", { name: "Keep visit" })).toBeFocused();
  await scanAxe(page);
  await page.screenshot({ path: info.outputPath("booking-cancel-dialog-en-EG-768.png"), fullPage: true });

  // Keyboard Escape closes dialog and restores focus to trigger; verify forced-colors and 200% text scaling.
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(page.getByRole("button", { name: "Review cancellation" })).toBeFocused();
  await page.emulateMedia({ forcedColors: "active" });
  await page.evaluate(() => { document.documentElement.style.fontSize = "200%"; });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(768);
  await page.evaluate(() => { document.documentElement.style.fontSize = ""; });
  await page.emulateMedia({ forcedColors: "none" });

  await page.getByRole("button", { name: "Review cancellation" }).click();
  await expect(dialog).toBeVisible();
  await dialog.getByRole("button", { name: "Confirm cancellation" }).click();
  await expect(page.getByText("Cancellation terms changed. Review the updated policy version and confirm again.")).toBeVisible();
  await page.getByRole("button", { name: "Review cancellation" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Confirm cancellation" }).click();
  await expect(page.getByText("Completed, cancelled, expired, or moved visits cannot be edited.")).toBeVisible();
});
