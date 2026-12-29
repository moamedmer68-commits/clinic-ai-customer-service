import { expect, test, type Page } from "@playwright/test";
import axe from "axe-core";

const CLINIC_ID = "11111111-1111-4111-8111-111111111111";
const BRANCH_ID = "22222222-2222-4222-8222-222222222222";
const DOC_1 = "aaaa1111-1111-4111-8111-111111111111";
const DOC_2 = "bbbb2222-2222-4222-8222-222222222222";

async function assertAccessible(page: Page) {
  await page.addScriptTag({ content: axe.source });
  const violations = await page.evaluate(async () => {
    const scanner = (window as Window & { axe: typeof axe }).axe;
    const result = await scanner.run({
      runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] },
    });
    return result.violations.map(({ id, nodes }) => ({ id, targets: nodes.map(({ target }) => target) }));
  });
  expect(violations).toEqual([]);
  const overflow = await page.evaluate(() => ({ w: innerWidth, s: document.documentElement.scrollWidth }));
  expect(overflow.s).toBeLessThanOrEqual(overflow.w);
}

async function mockDirectory(page: Page, options: { denyDecision?: boolean } = {}) {
  let published = true;
  let applications = [
    { clinic_id: CLINIC_ID, slug: "lotus-heart", name_ar: "مركز اللوتس", name_en: "Lotus Center", status: "draft", verifications: [] },
  ];
  let queue = [
    {
      id: "33333333-3333-4333-8333-333333333333",
      clinic_id: CLINIC_ID,
      branch_id: BRANCH_ID,
      branch_revision: 1,
      doctor_id: null,
      status: "pending",
      reason_code: null,
      expires_at: "2027-12-28T12:00:00Z",
      revision: 1,
    },
  ];
  let obligations = [
    {
      id: "44444444-4444-4444-8444-444444444444",
      branch_id: BRANCH_ID,
      doctor_id: DOC_1,
      patient_ref: "PAT-SYN-001",
      scheduled_at: "2026-12-29T14:00:00Z",
      status: "booked",
    },
  ];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const path = url.pathname;
    const method = req.method();
    const json = (val: unknown, status = 200) => route.fulfill({ json: val, status });

    if (path.endsWith("/applications") && method === "GET") return json({ items: applications });
    if (path.endsWith("/applications") && method === "POST") {
      const body = req.postDataJSON();
      applications = [
        { clinic_id: "55555555-5555-4555-8555-555555555555", slug: body.slug, name_ar: body.name_ar, name_en: body.name_en, status: "draft", verifications: [] },
        ...applications,
      ];
      return json({ clinic_id: "55555555-5555-4555-8555-555555555555", branch_id: BRANCH_ID, status: "draft" }, 201);
    }
    if (path.endsWith("/admin/verifications") && method === "GET") return json({ items: queue });
    if (/\/admin\/verifications\/[^/]+\/decision$/.test(path) && method === "POST") {
      if (options.denyDecision) return json({ error: { code: "forbidden", message: "denied" } }, 403);
      queue = [{ ...queue[0], status: "approved", revision: 2 }];
      return json(queue[0]);
    }
    if (path.endsWith("/schedule-imports/preview") && method === "POST") {
      return json({
        accepted_count: 0,
        quarantined_count: 1,
        accepted: [],
        quarantined: [{ row_index: 0, reason_code: "ambiguous_doctor_name" }],
      });
    }
    if (/\/admin\/clinics\/[^/]+\/status$/.test(path) && method === "POST") {
      published = false;
      obligations = obligations.map((o) => ({ ...o, status: "follow_up_required" }));
      return json({ clinic_id: CLINIC_ID, status: "active", published: false });
    }
    if (path.endsWith("/continuity") && method === "GET") {
      return json({ clinic_id: CLINIC_ID, clinic_status: published ? "active" : "suspended", booking_allowed: published, items: obligations });
    }
    if (path.endsWith("/preview") && method === "GET") {
      if (!published) return json({ error: { code: "not_found", message: "unavailable" } }, 404);
      return json({
        clinic_id: CLINIC_ID,
        slug: "lotus-heart",
        name: "Lotus Center",
        labels: { ar: "مركز اللوتس", en: "Lotus Center" },
        policy_version: 1,
        booking_allowed: true,
        branches: [
          {
            id: BRANCH_ID,
            code: "nasr-east",
            name: "Nasr City",
            labels: { ar: "فرع مدينة نصر", en: "Nasr City Branch" },
            area: { code: "cairo-nasr", ar: "مدينة نصر", en: "Nasr City" },
            public_phone: "+20224001100",
            tz: "Africa/Cairo",
            approved_revision: 2,
            doctors: [
              {
                doctor_id: DOC_1,
                assignment_id: "66666666-6666-4666-8666-666666666666",
                name: "Dr. Sara Mansour",
                labels: { ar: "د. سارة منصور", en: "Dr. Sara Mansour" },
                gender: "female",
                photo_key: null,
                specializations: [{ code: "cardiology", ar: "أمراض القلب", en: "Cardiology", is_primary: true }],
                qualifications: [{ title: "MD Cardiology", institution: "Cairo University", year: 2018 }],
                services: [
                  {
                    service_id: "77777777-7777-4777-8777-777777777777",
                    consultation_type: "follow_up",
                    channel: "in_person",
                    labels: { ar: "استشارة متابعة", en: "Follow-up visit" },
                    minutes: 20,
                    buffer_before: 0,
                    buffer_after: 15,
                    price: { id: "88888888-8888-4888-8888-888888888888", amount_minor: 35000, currency: "EGP", valid_from: "2026-12-28T00:00:00Z", valid_until: null },
                  },
                ],
              },
              {
                doctor_id: DOC_2,
                assignment_id: "99999999-9999-4999-8999-999999999999",
                name: "Dr. Sara Mansour",
                labels: { ar: "د. سارة منصور", en: "Dr. Sara Mansour" },
                gender: "female",
                photo_key: null,
                specializations: [{ code: "dermatology", ar: "الأمراض الجلدية", en: "Dermatology", is_primary: true }],
                qualifications: [],
                services: [],
              },
            ],
          },
        ],
      });
    }
    throw new Error("Unexpected directory request: " + method + " " + path);
  });
}

test("public preview separates namesake doctors, formats EGP/RTL and quarantines ambiguous X31 imports", async ({ page }, info) => {
  await mockDirectory(page);
  await page.setViewportSize({ width: 360, height: 900 });
  await page.goto("/work/preview?lang=ar-EG");
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.getByText("aaaa1111")).toBeVisible();
  await expect(page.getByText("bbbb2222")).toBeVisible();
  await expect(page.getByText("أمراض القلب")).toBeVisible();
  await expect(page.getByText("الأمراض الجلدية")).toBeVisible();
  await page.getByRole("button", { name: "تشغيل فحص الاستيراد" }).click();
  await expect(page.getByText("ambiguous_doctor_name")).toBeVisible();
  await assertAccessible(page);
  await page.screenshot({ path: info.outputPath("preview-x31-ar-EG-360.png"), fullPage: true });
});

test("applicant submits draft clinic and admin reviews verification with safe denial and confirmation", async ({ page }, info) => {
  let deny = true;
  await mockDirectory(page, { get denyDecision() { return deny; } });
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto("/work/start?lang=en-EG");
  await page.locator('[name="slug"]').fill("nile-care");
  await page.locator('[name="legal_name"]').fill("Nile Care LLC");
  await page.locator('[name="name_ar"]').fill("عيادة النيل");
  await page.locator('[name="name_en"]').fill("Nile Care");
  await page.locator('[name="branch_code"]').fill("dokki-1");
  await page.locator('[name="branch_ar"]').fill("فرع الدقي");
  await page.locator('[name="branch_en"]').fill("Dokki Branch");
  await page.locator('[name="public_phone"]').fill("+20233334444");
  await page.getByRole("button", { name: "Save draft application" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Draft clinic application saved" })).toBeVisible();

  await page.getByRole("button", { name: "Admin review" }).click();
  await page.getByRole("button", { name: "Approve" }).click();
  const dialog = page.getByRole("dialog", { name: "Approve" });
  await expect(dialog.getByRole("button", { name: "Cancel" })).toBeFocused();
  await dialog.getByRole("button", { name: "Confirm decision" }).click();
  await expect(dialog.getByRole("status")).toContainText("cannot complete this action");
  deny = false;
  await dialog.getByRole("button", { name: "Confirm decision" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Verification decision recorded" })).toBeVisible();
  await assertAccessible(page);
  await page.screenshot({ path: info.outputPath("admin-review-en-EG-1280.png"), fullPage: true });
});

test("X32 isolation stops new bookings immediately while preserving staff continuity list", async ({ page }, info) => {
  await mockDirectory(page);
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto("/work/branches?lang=en-EG");
  await expect(page.getByText("PAT-SYN-001")).toBeVisible();
  await page.getByRole("button", { name: "Disable clinic publication (X32)" }).click();
  await expect(page.getByText("New bookings stopped")).toBeVisible();
  await expect(page.getByText("Follow-up required")).toBeVisible();
  await assertAccessible(page);
  await page.screenshot({ path: info.outputPath("x32-continuity-en-EG-1280.png"), fullPage: true });
  await page.getByRole("button", { name: "Public preview" }).click();
  await expect(page.getByText("This clinic is not currently published.")).toBeVisible();
});
