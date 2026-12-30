import { expect, test, type Page } from "@playwright/test";
import axe from "axe-core";

const CLINIC_ID = "00000000-0000-4000-8000-000000000101";
const BRANCH_ID = "00000000-0000-4000-8000-000000000102";
const SLOT_ID = "00000000-0000-4000-8000-000000000103";
const SERVICE_ID = "00000000-0000-4000-8000-000000000104";
const DOC_1_ID = "00000000-0000-4000-8000-000000000201";
const DOC_2_ID = "00000000-0000-4000-8000-000000000202";
const DEL_ACTIVE_ID = "00000000-0000-4000-8000-000000000301";
const DEL_PENDING_ID = "00000000-0000-4000-8000-000000000302";
const BEN_PATIENT_ID = "00000000-0000-4000-8000-000000000401";
const DELEGATE_USER_ID = "00000000-0000-4000-8000-000000000402";
const APPT_ID = "00000000-0000-4000-8000-000000000501";

async function checkAxe(page: Page) {
  await page.addScriptTag({ content: axe.source });
  const violations = await page.evaluate(async () =>
    (
      await (window as any).axe.run({
        runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"] },
      })
    ).violations.map((v: { id: string }) => v.id),
  );
  expect(violations).toEqual([]);
}

test("US1 (P05 Favorites 320px EN/AR): remove favorite affects only own list, restores on error, zero axe violations", async ({
  page,
}, testInfo) => {
  await page.setViewportSize({ width: 320, height: 780 });
  let failDeleteOnce = true;
  let favorites = [
    {
      id: "fav-1",
      version: 1,
      doctor_id: DOC_1_ID,
      doctor_labels: { ar: "د. سارة منصور", en: "Dr. Sara Mansour" },
      gender: "female",
      specializations: [{ code: "pediatrics", ar: "طب الأطفال", en: "Pediatrics" }],
      availability_links: [
        {
          clinic_id: CLINIC_ID,
          clinic_slug: "family-alpha",
          clinic_labels: { ar: "عيادة العائلة ألفا", en: "Family Clinic Alpha" },
          branch_id: BRANCH_ID,
          branch_labels: { ar: "فرع مدينة نصر", en: "Nasr City Branch" },
          service_id: SERVICE_ID,
          service_labels: { ar: "كشف أول", en: "First Visit" },
          amount_minor: 35000,
          currency: "EGP",
          availability_path: `/book/${SERVICE_ID}?clinic=${CLINIC_ID}&branch=${BRANCH_ID}`,
        },
      ],
      saved_at: "2026-12-28T10:00:00Z",
    },
    {
      id: "fav-2",
      version: 1,
      doctor_id: DOC_2_ID,
      doctor_labels: { ar: "د. كريم فؤاد", en: "Dr. Karim Fouad" },
      gender: "male",
      specializations: [{ code: "cardiology", ar: "القلب", en: "Cardiology" }],
      availability_links: [],
      saved_at: "2026-12-28T11:00:00Z",
    },
  ];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname.replace("/api/v1", "");
    if (path === "/me/favorites" && req.method() === "GET") {
      await route.fulfill({
        json: {
          subject_user_id: DELEGATE_USER_ID,
          patient_id: BEN_PATIENT_ID,
          items: favorites,
          generated_at: "2026-12-29T12:00:00Z",
        },
      });
    } else if (path === `/me/favorites/${DOC_1_ID}` && req.method() === "DELETE") {
      if (failDeleteOnce) {
        failDeleteOnce = false;
        await route.fulfill({
          status: 503,
          json: { error: { code: "unavailable", message: "Temporary error" } },
        });
      } else {
        favorites = favorites.filter((f) => f.doctor_id !== DOC_1_ID);
        await route.fulfill({ status: 204 });
      }
    } else {
      await route.fulfill({ status: 404, json: { error: { code: "not_found" } } });
    }
  });

  await page.goto("/me/favorites?lang=en-EG");
  await expect(page.getByRole("heading", { name: "Saved doctors" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Dr. Sara Mansour" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Dr. Karim Fouad" })).toBeVisible();
  await checkAxe(page);

  // First remove fails -> list is restored immediately
  await page.getByRole("button", { name: "Remove" }).first().click();
  await expect(page.getByRole("alert")).toContainText("restored");
  await expect(page.getByRole("heading", { name: "Dr. Sara Mansour" })).toBeVisible();

  // Second remove succeeds -> only Dr. Sara removed, Dr. Karim remains, visits untouched notice visible
  await page.getByRole("button", { name: "Remove" }).first().click();
  await expect(page.getByRole("heading", { name: "Dr. Sara Mansour" })).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Dr. Karim Fouad" })).toBeVisible();
  await expect(page.getByRole("status")).toContainText("Your booked visits were not changed");

  // Switch to Egyptian Arabic RTL at 320px and check overflow, 200% zoom, and forced-colors
  await page.getByRole("button", { name: "العربية" }).click();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.getByRole("heading", { name: "الأطباء المفضلين" })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  await checkAxe(page);
  await page.screenshot({ path: testInfo.outputPath("01-favorites-ar-320.png"), fullPage: true });

  await page.evaluate(() => {
    document.documentElement.style.fontSize = "200%";
  });
  await expect(page.getByRole("heading", { name: "د. كريم فؤاد" })).toBeVisible();
  await page.emulateMedia({ forcedColors: "active" });
  await checkAxe(page);
  await page.emulateMedia({ forcedColors: "none" });
  await page.evaluate(() => {
    document.documentElement.style.fontSize = "";
  });
});

test("US2 (P04 Family access 1280px EN): select beneficiary, acting-as banner persists through review & confirmation", async ({
  page,
}, testInfo) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  let booked = false;

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname.replace("/api/v1", "");
    if (path === "/me/delegations" && req.method() === "GET") {
      await route.fulfill({
        json: {
          acting_user: { user_id: DELEGATE_USER_ID, patient_id: "self-pat", display_name: "Omar Hassan" },
          granted: [],
          received: [
            {
              id: DEL_ACTIVE_ID,
              version: 2,
              patient_id: BEN_PATIENT_ID,
              beneficiary_name: "Nada Hassan",
              delegate_id: DELEGATE_USER_ID,
              delegate_name: "Omar Hassan",
              requested_by: BEN_PATIENT_ID,
              role_for_caller: "delegate",
              acting_user: { user_id: DELEGATE_USER_ID, display_name: "Omar Hassan" },
              authority: "family_member",
              rights: ["view", "book"],
              permitted_actions: ["view", "book"],
              can_book_now: true,
              evidence_file_id: "ev-1",
              status: "active",
              reason_code: "verified_id",
              valid_from: "2026-12-28T08:00:00Z",
              expires_at: "2027-01-28T08:00:00Z",
              reviewed_at: "2026-12-28T09:00:00Z",
              revoked_at: null,
              created_at: "2026-12-28T08:00:00Z",
            },
            {
              id: DEL_PENDING_ID,
              version: 1,
              patient_id: "pending-pat",
              beneficiary_name: "Pending Relative",
              delegate_id: DELEGATE_USER_ID,
              delegate_name: "Omar Hassan",
              requested_by: "pending-pat",
              role_for_caller: "delegate",
              acting_user: { user_id: DELEGATE_USER_ID, display_name: "Omar Hassan" },
              authority: "caregiver",
              rights: ["view", "book"],
              permitted_actions: [],
              can_book_now: false,
              evidence_file_id: "ev-2",
              status: "pending_review",
              reason_code: null,
              valid_from: "2026-12-28T08:00:00Z",
              expires_at: "2027-01-28T08:00:00Z",
              reviewed_at: null,
              revoked_at: null,
              created_at: "2026-12-28T08:00:00Z",
            },
          ],
          generated_at: "2026-12-29T12:00:00Z",
        },
      });
    } else if (path === `/me/delegations/${DEL_ACTIVE_ID}/appointments`) {
      await route.fulfill({
        json: {
          delegation_id: DEL_ACTIVE_ID,
          authority: "family_member",
          acting_user: { user_id: DELEGATE_USER_ID, display_name: "Omar Hassan" },
          beneficiary_patient_id: BEN_PATIENT_ID,
          beneficiary_name: "Nada Hassan",
          delegation_rights: ["view", "book"],
          items: booked
            ? [
                {
                  id: APPT_ID,
                  version: 1,
                  status: "confirmed",
                  public_reference: "CD-DEL018TEST",
                  clinic_id: CLINIC_ID,
                  branch_id: BRANCH_ID,
                  slot_id: SLOT_ID,
                  doctor_id: DOC_1_ID,
                  service_id: SERVICE_ID,
                  patient_id: BEN_PATIENT_ID,
                  patient_name: "Nada Hassan",
                  starts_at: "2026-12-31T09:00:00Z",
                  ends_at: "2026-12-31T09:20:00Z",
                  tz: "Africa/Cairo",
                  amount_minor: 35000,
                  currency: "EGP",
                  policy_version: 1,
                  price_version: 1,
                  clinic_labels: { ar: "عيادة العائلة ألفا", en: "Family Clinic Alpha" },
                  branch_labels: { ar: "فرع مدينة نصر", en: "Nasr City Branch" },
                  doctor_labels: { ar: "د. سارة منصور", en: "Dr. Sara Mansour" },
                  service_labels: { ar: "كشف أسرة", en: "Family Consultation" },
                  permitted_actions: [],
                },
              ]
            : [],
          generated_at: "2026-12-29T12:00:00Z",
        },
      });
    } else if (path === `/clinics/${CLINIC_ID}/branches/${BRANCH_ID}/delegated-appointments`) {
      expect(req.headers()["idempotency-key"]).toBeTruthy();
      const body = req.postDataJSON();
      expect(body.delegation_id).toBe(DEL_ACTIVE_ID);
      expect(body.beneficiary_patient_id).toBe(BEN_PATIENT_ID);
      booked = true;
      await route.fulfill({
        status: 201,
        json: {
          delegation_id: DEL_ACTIVE_ID,
          authority: "family_member",
          acting_user: { user_id: DELEGATE_USER_ID, display_name: "Omar Hassan" },
          beneficiary_patient_id: BEN_PATIENT_ID,
          beneficiary_name: "Nada Hassan",
          permitted_actions: [],
          delegation_rights: ["view", "book"],
          receipt: {
            id: APPT_ID,
            version: 1,
            status: "confirmed",
            public_reference: "CD-DEL018TEST",
            clinic_id: CLINIC_ID,
            branch_id: BRANCH_ID,
            slot_id: SLOT_ID,
            doctor_id: DOC_1_ID,
            service_id: SERVICE_ID,
            patient_id: BEN_PATIENT_ID,
            patient_name: "Nada Hassan",
            starts_at: "2026-12-31T09:00:00Z",
            ends_at: "2026-12-31T09:20:00Z",
            tz: "Africa/Cairo",
            amount_minor: 35000,
            currency: "EGP",
            policy_version: 1,
            price_version: 1,
            clinic_labels: { ar: "عيادة العائلة ألفا", en: "Family Clinic Alpha" },
            branch_labels: { ar: "فرع مدينة نصر", en: "Nasr City Branch" },
            doctor_labels: { ar: "د. سارة منصور", en: "Dr. Sara Mansour" },
            service_labels: { ar: "كشف أسرة", en: "Family Consultation" },
            permitted_actions: [],
          },
        },
      });
    } else {
      await route.fulfill({ status: 404, json: { error: { code: "not_found" } } });
    }
  });

  const params = new URLSearchParams({
    lang: "en-EG",
    clinic: CLINIC_ID,
    branch: BRANCH_ID,
    slot: SLOT_ID,
    service: SERVICE_ID,
    starts_at: "2026-12-31T09:00:00Z",
    ends_at: "2026-12-31T09:20:00Z",
    amount_minor: "35000",
    policy_version: "1",
    price_version: "1",
  });
  await page.goto(`/me/family?${params.toString()}`);

  await expect(page.getByRole("heading", { name: "Family access & delegation" })).toBeVisible();
  // Pending grant has no select/book button; only active grant does!
  await expect(page.getByRole("button", { name: "Select beneficiary & review visit" })).toHaveCount(1);
  await page.getByRole("button", { name: "Select beneficiary & review visit" }).click();

  // Acting-as / Booking-for banner is visible through review
  const banner = page.getByRole("region", { name: "Active delegation context" });
  await expect(banner).toBeVisible();
  await expect(banner).toContainText("Omar Hassan");
  await expect(banner).toContainText("Nada Hassan");
  await expect(banner).toContainText("View visits");
  await expect(banner).toContainText("Book visits");
  await checkAxe(page);

  await page.getByRole("button", { name: "Confirm visit for beneficiary" }).click();
  await expect(page.getByRole("heading", { name: "Delegated visit confirmed" })).toBeVisible();
  await expect(page.getByText("CD-DEL018TEST").first()).toBeVisible();
  // Banner STILL visible through confirmation
  await expect(banner).toContainText("Nada Hassan");
  // Booking-only grant shows no cancel button
  await expect(page.getByRole("button", { name: "Cancel visit" })).toHaveCount(0);
  await checkAxe(page);
  await page.screenshot({ path: testInfo.outputPath("02-delegated-confirm-en-1280.png"), fullPage: true });
});

test("US3 (P04 Family access 768px AR RTL): grant withdrawn while review open blocks confirm & read immediately", async ({
  page,
}, testInfo) => {
  await page.setViewportSize({ width: 768, height: 1024 });
  let revoked = false;

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname.replace("/api/v1", "");
    if (path === "/me/delegations" && req.method() === "GET") {
      await route.fulfill({
        json: {
          acting_user: { user_id: DELEGATE_USER_ID, patient_id: "self-pat", display_name: "عمر حسن" },
          granted: [],
          received: [
            {
              id: DEL_ACTIVE_ID,
              version: revoked ? 3 : 2,
              patient_id: BEN_PATIENT_ID,
              beneficiary_name: revoked ? null : "ندى حسن",
              delegate_id: DELEGATE_USER_ID,
              delegate_name: "عمر حسن",
              requested_by: BEN_PATIENT_ID,
              role_for_caller: "delegate",
              acting_user: { user_id: DELEGATE_USER_ID, display_name: "عمر حسن" },
              authority: "family_member",
              rights: ["view", "book"],
              permitted_actions: revoked ? [] : ["view", "book"],
              can_book_now: !revoked,
              evidence_file_id: "ev-1",
              status: revoked ? "revoked" : "active",
              reason_code: revoked ? "withdrawn_by_beneficiary" : "verified_id",
              valid_from: "2026-12-28T08:00:00Z",
              expires_at: "2027-01-28T08:00:00Z",
              reviewed_at: "2026-12-28T09:00:00Z",
              revoked_at: revoked ? "2026-12-29T12:05:00Z" : null,
              created_at: "2026-12-28T08:00:00Z",
            },
          ],
          generated_at: "2026-12-29T12:00:00Z",
        },
      });
    } else if (path === `/me/delegations/${DEL_ACTIVE_ID}/appointments`) {
      if (revoked) {
        await route.fulfill({ status: 404, json: { error: { code: "not_found", message: "السجل ده غير متاح." } } });
      } else {
        await route.fulfill({
          json: {
            delegation_id: DEL_ACTIVE_ID,
            authority: "family_member",
            acting_user: { user_id: DELEGATE_USER_ID, display_name: "عمر حسن" },
            beneficiary_patient_id: BEN_PATIENT_ID,
            beneficiary_name: "ندى حسن",
            delegation_rights: ["view", "book"],
            items: [],
            generated_at: "2026-12-29T12:00:00Z",
          },
        });
      }
    } else if (path === `/clinics/${CLINIC_ID}/branches/${BRANCH_ID}/delegated-appointments`) {
      await route.fulfill({ status: 404, json: { error: { code: "not_found", message: "السجل ده غير متاح." } } });
    } else {
      await route.fulfill({ status: 404, json: { error: { code: "not_found" } } });
    }
  });

  const params = new URLSearchParams({
    lang: "ar-EG",
    clinic: CLINIC_ID,
    branch: BRANCH_ID,
    slot: SLOT_ID,
    service: SERVICE_ID,
    starts_at: "2026-12-31T09:00:00Z",
    ends_at: "2026-12-31T09:20:00Z",
    amount_minor: "35000",
    policy_version: "1",
    price_version: "1",
  });
  await page.goto(`/me/family?${params.toString()}`);
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");

  // Open review while grant is active
  await page.getByRole("button", { name: "اختيار المستفيد ومراجعة الموعد" }).click();
  await expect(page.getByRole("region", { name: "سياق التفويض النشط" })).toContainText("ندى حسن");

  // Beneficiary withdraws grant while review is open!
  revoked = true;
  await page.getByRole("button", { name: "تأكيد الموعد لصالح المستفيد" }).click();

  // Confirm fails immediately, active subject & beneficiary details cleared, zero confirmation shown!
  await expect(page.getByRole("alert")).toContainText("تم سحب التفويض");
  await expect(page.getByRole("region", { name: "سياق التفويض النشط" })).toHaveCount(0);
  await expect(page.getByText("ندى حسن")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "اختيار المستفيد ومراجعة الموعد" })).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(768);
  await checkAxe(page);
  await page.screenshot({ path: testInfo.outputPath("03-revoked-ar-768.png"), fullPage: true });
});
