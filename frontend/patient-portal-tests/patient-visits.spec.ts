import { expect, test, type Page } from "@playwright/test";
import axe from "axe-core";

const CLINIC = { en: "Nile Care Clinic", ar: "عيادة رعاية النيل" };
const BRANCH = { en: "Maadi Branch", ar: "فرع المعادي" };
const DOCTOR = { en: "Dr. Sara Mansour", ar: "د. سارة منصور" };
const SERVICE = { en: "First visit", ar: "كشف أول" };

const SLOT_1_OLD = {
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

const SLOT_1_NEW = {
  ...SLOT_1_OLD,
  pricing_id: "price-2",
  price_version: 2,
  amount_minor: 34000,
  policy_version: 2,
};

const SLOT_2 = {
  ...SLOT_1_NEW,
  id: "slot-2",
  starts_at: "2026-12-30T08:00:00Z",
  ends_at: "2026-12-30T08:25:00Z",
};

function makeProfile(id: string, name: string, email: string, locale: "ar-EG" | "en-EG" = "ar-EG", version = 1) {
  return {
    user: {
      id,
      display_name: name,
      email,
      phone: "+201001234567",
      locale,
      status: "active",
      audience: "patient",
      version,
      mfa_enabled: false,
    },
    patient: {
      id: `pat-${id}`,
      display_name: name,
      birth_date: "1992-04-15",
      status: "active",
      version: 1,
    },
    session: {
      id: `sess-${id}`,
      audience: "patient",
      mfa_verified: false,
      expires_at: "2026-12-31T00:00:00Z",
    },
  };
}

function makeVisit(overrides: Record<string, unknown> = {}) {
  return {
    id: "appt-10",
    version: 1,
    status: "confirmed",
    current_status: "confirmed",
    bucket: "upcoming",
    public_reference: "CD-1010202699",
    clinic_id: "clinic-a",
    branch_id: "branch-a",
    slot_id: SLOT_1_NEW.id,
    doctor_id: SLOT_1_NEW.doctor_id,
    service_id: "svc-1",
    patient_id: "pat-user-a",
    clinic_patient_id: "cp-1",
    patient_name: "نور حسام",
    starts_at: SLOT_1_NEW.starts_at,
    ends_at: SLOT_1_NEW.ends_at,
    tz: "Africa/Cairo",
    pricing_id: SLOT_1_NEW.pricing_id,
    price_version: 2,
    amount_minor: 34000,
    currency: "EGP",
    policy_version: 2,
    current_clinic_policy_version: 2,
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

test("US1 + T13 Arabic RTL 320px guest picks slot, signs in, switches locale with changed fee announcement, confirms printable receipt", async ({ page }, info) => {
  await page.setViewportSize({ width: 320, height: 820 });
  let authenticated = false;
  let feeBumped = false;
  const profileA = makeProfile("user-a", "نور حسام", "nour@example.invalid", "ar-EG");
  const confirmed = makeVisit();

  await page.route("**/api/v1/me", async (route) => {
    if (!authenticated) {
      await route.fulfill({ status: 401, json: { error: { code: "unauthorized", message: "يلزم تسجيل الدخول." } } });
      return;
    }
    await route.fulfill({ json: profileA, headers: { ETag: '"1"' } });
  });

  await page.route("**/api/v1/auth/login", async (route) => {
    authenticated = true;
    await route.fulfill({
      json: { status: "authenticated", ...profileA, csrf_token: "csrf-us1" },
    });
  });

  await page.route("**/api/v1/clinics/clinic-a/branches/branch-a/slots?*", async (route) => {
    const activeSlot = feeBumped ? SLOT_1_NEW : SLOT_1_OLD;
    await route.fulfill({
      json: { items: [activeSlot, SLOT_2], branch_labels: BRANCH, service_labels: SERVICE, doctor_labels: DOCTOR },
    });
  });

  await page.route("**/api/v1/clinics/clinic-a/branches/branch-a/appointments", async (route) => {
    const data = route.request().postDataJSON();
    expect(data.expected_amount_minor).toBe(34000);
    expect(data.expected_policy_version).toBe(2);
    await route.fulfill({ status: 201, json: { replayed: false, status_code: 201, receipt: confirmed } });
  });

  await page.route("**/api/v1/visits/appt-10", (route) => route.fulfill({ json: confirmed }));

  // 1. Guest picks slot on narrow Arabic B01 page.
  await page.goto("/book/svc-1?clinic=clinic-a&branch=branch-a&date=2026-12-30&lang=ar-EG");
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.getByRole("heading", { name: "اختار موعد الزيارة" })).toBeVisible();
  await page.getByRole("button", { name: "متابعة للمراجعة" }).click();

  // 2. Redirected to I01 sign-in with saved selection banner.
  await expect(page.getByText("الموعد اللي اخترته محفوظ.")).toBeVisible();
  await page.getByLabel("البريد الإلكتروني").fill("nour@example.invalid");
  await page.getByLabel("كلمة المرور").fill("CareDesk-Patient-2026!");
  await page.getByRole("button", { name: "دخول ومتابعة" }).click();

  // 3. Resumed on B02 review with authenticated beneficiary name and 300 EGP.
  await expect(page.getByRole("heading", { name: "راجع بيانات الزيارة قبل التأكيد" })).toBeVisible();
  await expect(page.getByText("نور حسام")).toBeVisible();
  await page.getByRole("checkbox").check();

  // 4. Clinic bumps fee to 340 EGP v2 and patient switches locale to en-EG -> announces old & new fee, clears agreement, focuses alert!
  feeBumped = true;
  await page.getByRole("button", { name: "English" }).click();
  await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
  await expect(page.getByRole("alert")).toContainText("EGP 300");
  await expect(page.getByRole("alert")).toContainText("EGP 340");
  await expect(page.getByRole("checkbox")).not.toBeChecked();

  // Switch back to Arabic RTL, re-agree with updated terms, and confirm once into printable B03 receipt.
  await page.getByRole("button", { name: "العربية" }).click();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "تأكيد الحجز" }).click();

  await expect(page.getByRole("heading", { name: "تم تأكيد الحجز" })).toBeVisible();
  await expect(page.getByText("CD-1010202699")).toBeVisible();
  await expect(page.getByRole("button", { name: "طباعة الإيصال" })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  await scanAxe(page);
  await page.screenshot({ path: info.outputPath("portal-receipt-ar-EG-320.png"), fullPage: true });
});

test("US2 + T06 + T10 + T22 timeout recovery in upcoming visits, keyboard-only tabs/profile/direct support with AI offline", async ({ page }, info) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  let profile = makeProfile("user-a", "Nour Hossam", "nour@example.invalid", "en-EG", 1);
  let committedOnServer = false;
  let bookAttempts = 0;
  const confirmed = makeVisit({ patient_name: "Nour Hossam" });
  const tickets: Record<string, unknown>[] = [];

  await page.addInitScript(({ slot, branch, doctor, service }) => {
    sessionStorage.setItem("caredesk_csrf", "csrf-us2");
    sessionStorage.setItem("caredesk_portal_subject", "user-a");
    sessionStorage.setItem("caredesk_guest_selection", JSON.stringify({
      clinicId: "clinic-a",
      branchId: "branch-a",
      serviceId: "svc-1",
      slotId: slot.id,
      day: "2026-12-30",
      observedSlot: slot,
      branchLabels: branch,
      doctorLabels: doctor,
      serviceLabels: service,
    }));
  }, { slot: SLOT_1_NEW, branch: BRANCH, doctor: DOCTOR, service: SERVICE });

  await page.route("**/api/v1/me", async (route) => {
    if (route.request().method() === "PATCH") {
      const body = route.request().postDataJSON();
      expect(route.request().headers()["if-match"]).toBe('"1"');
      profile = makeProfile("user-a", body.display_name, "nour@example.invalid", body.locale, 2);
      await route.fulfill({ json: profile, headers: { ETag: '"2"' } });
      return;
    }
    await route.fulfill({ json: profile, headers: { ETag: `"${profile.user.version}"` } });
  });

  await page.route("**/api/v1/clinics/clinic-a/branches/branch-a/slots?*", (route) =>
    route.fulfill({ json: { items: [SLOT_1_NEW, SLOT_2], branch_labels: BRANCH, service_labels: SERVICE, doctor_labels: DOCTOR } }),
  );

  await page.route("**/api/v1/clinics/clinic-a/branches/branch-a/appointments", async (route) => {
    bookAttempts += 1;
    // Simulate network drop / timeout after submit.
    await route.abort("timedout");
  });

  await page.route("**/api/v1/me/appointments?*", async (route) => {
    const url = new URL(route.request().url());
    const bucket = url.searchParams.get("bucket") ?? "upcoming";
    const items = committedOnServer && bucket !== "past" ? [confirmed] : [];
    await route.fulfill({
      json: {
        subject_user_id: "user-a",
        patient_id: "pat-user-a",
        bucket,
        items,
        next_cursor: null,
        generated_at: "2026-12-29T07:00:00Z",
      },
    });
  });

  await page.route("**/api/v1/tickets", async (route) => {
    if (route.request().method() === "POST") {
      const data = route.request().postDataJSON();
      const created = {
        id: "tkt-1",
        version: 1,
        public_reference: "HD-10102026AA",
        kind: data.kind,
        summary: data.summary,
        status: "acknowledged",
        awaiting_human_response: true,
        clinic_id: data.clinic_id ?? null,
        branch_id: data.branch_id ?? null,
        appointment_id: data.appointment_id ?? null,
        appointment_reference: data.appointment_id ? "CD-1010202699" : null,
        clinic_labels: CLINIC,
        branch_labels: BRANCH,
        due_at: "2026-12-30T07:00:00Z",
        closed_at: null,
        created_at: "2026-12-29T07:00:00Z",
        updated_at: "2026-12-29T07:00:00Z",
        permitted_actions: ["reply", "close"],
        replies: [{
          id: "rep-1",
          sequence: 1,
          author_role: "system",
          body: "Request received and queued for our support team. This is an automatic acknowledgment, not yet a human support reply.",
          created_at: "2026-12-29T07:00:00Z",
        }],
      };
      tickets.unshift(created);
      await route.fulfill({ status: 201, json: { replayed: false, ticket: created }, headers: { ETag: '"1"' } });
      return;
    }
    await route.fulfill({ json: { subject_user_id: "user-a", items: tickets } });
  });

  // 1. Submit booking -> timeout -> clearly pending (NO auto-retry).
  await page.goto("/book/review?lang=en-EG");
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Confirm booking" }).click();
  await expect(page.getByText("Confirmation status is still pending")).toBeVisible();
  expect(bookAttempts).toBe(1);

  // 2. Open My visits while unresolved -> clearly pending with Check booking status & Contact support.
  await page.getByRole("button", { name: "Open my visits" }).click();
  await expect(page.getByText("Unresolved booking confirmation")).toBeVisible();

  // 3. Server finishes committing -> reopening Home/Visits reconciles pending banner & shows reference ONCE!
  committedOnServer = true;
  await page.getByRole("link", { name: "Home" }).click();
  await expect(page.getByText("Booking verified in your visits")).toBeVisible();
  await expect(page.getByText("CD-1010202699")).toBeVisible();
  expect(bookAttempts).toBe(1);

  // 4. Keyboard-only Upcoming/Past tab switch on P02 Visits.
  await page.getByRole("link", { name: "My visits" }).click();
  const upcomingTab = page.getByRole("tab", { name: "Upcoming" });
  await upcomingTab.focus();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("tab", { name: "Past & closed" })).toHaveAttribute("aria-selected", "true");
  await page.keyboard.press("ArrowLeft");
  await expect(upcomingTab).toHaveAttribute("aria-selected", "true");

  // 5. Profile P03 update with If-Match.
  await page.getByRole("link", { name: "Profile" }).click();
  await page.getByLabel("Full name").fill("Nour Hossam Ali");
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(page.getByText("Profile saved.")).toBeVisible();

  // 6. Direct AI-offline Customer Support P13 with distinct automatic acknowledgment vs human reply.
  await page.getByRole("link", { name: "Support" }).click();
  await page.getByLabel("How can we help?").fill("Need clinic entrance directions before my 9 AM visit.");
  await page.getByRole("button", { name: "Send support request" }).click();
  await expect(page.getByText("HD-10102026AA")).toBeVisible();
  await expect(page.getByText("Automatic acknowledgment — awaiting human support reply").first()).toBeVisible();
  await scanAxe(page);
  await page.screenshot({ path: info.outputPath("portal-support-en-EG-1280.png"), fullPage: true });
});

test("US3 Scenario 3 account switch wipes previous review and blocks foreign visit link with forced-colors and 200% text", async ({ page }, info) => {
  await page.setViewportSize({ width: 768, height: 900 });
  const profileB = makeProfile("user-b", "Mona Karim", "mona@example.invalid", "en-EG");

  // Seed leftover Patient A session state before Patient B opens Patient A's detail link!
  await page.addInitScript(({ slot }) => {
    sessionStorage.setItem("caredesk_portal_subject", "user-a");
    sessionStorage.setItem("caredesk_guest_selection", JSON.stringify({
      clinicId: "clinic-a",
      branchId: "branch-a",
      serviceId: "svc-1",
      slotId: slot.id,
      day: "2026-12-30",
      observedSlot: slot,
    }));
    sessionStorage.setItem("caredesk_pending_op", JSON.stringify({
      ownerUserId: "user-a",
      clinicId: "clinic-a",
      branchId: "branch-a",
      slotId: slot.id,
      operation: "booking_create",
      idempotencyKey: "secret-user-a-key",
      startsAt: slot.starts_at,
      amountMinor: 30000,
      createdAt: "2026-12-29T06:00:00Z",
    }));
  }, { slot: SLOT_1_OLD });

  await page.route("**/api/v1/me", (route) => route.fulfill({ json: profileB, headers: { ETag: '"1"' } }));
  await page.route("**/api/v1/visits/appt-user-a", (route) =>
    route.fulfill({ status: 404, json: { error: { code: "not_found", message: "This visit or slot is unavailable." } } }),
  );
  await page.route("**/api/v1/me/appointments?*", (route) =>
    route.fulfill({
      json: { subject_user_id: "user-b", patient_id: "pat-user-b", bucket: "upcoming", items: [], next_cursor: null, generated_at: "2026-12-29T07:00:00Z" },
    }),
  );

  await page.goto("/visits/appt-user-a?lang=en-EG");
  await expect(page.getByText("Signed-in account changed. Previous review details were cleared for your privacy.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Visit unavailable for this account" })).toBeVisible();
  await expect(page.getByText("secret-user-a-key")).toHaveCount(0);
  await expect(page.getByText("CD-1010202699")).toHaveCount(0);

  // Confirm sessionStorage wiped Patient A's pending op & guest selection.
  const remaining = await page.evaluate(() => ({
    pending: sessionStorage.getItem("caredesk_pending_op"),
    selection: sessionStorage.getItem("caredesk_guest_selection"),
    subject: sessionStorage.getItem("caredesk_portal_subject"),
  }));
  expect(remaining.pending).toBeNull();
  expect(remaining.selection).toBeNull();
  expect(remaining.subject).toBe("user-b");

  await scanAxe(page);
  await page.screenshot({ path: info.outputPath("portal-account-switch-en-EG-768.png"), fullPage: true });

  // Verify forced-colors and 200% text scaling with zero horizontal overflow.
  await page.emulateMedia({ forcedColors: "active" });
  await page.evaluate(() => { document.documentElement.style.fontSize = "200%"; });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(768);
});
