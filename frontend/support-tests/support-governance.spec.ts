import { expect, test, type Page } from "@playwright/test";
import axe from "axe-core";

const CLINIC_ID = "11111111-1111-4111-8111-111111111111";
const BRANCH_ID = "22222222-2222-4222-8222-222222222222";
const CASE_1_ID = "33333333-3333-4333-8333-333333333331";
const CASE_2_ID = "33333333-3333-4333-8333-333333333332";
const GRANT_1_ID = "44444444-4444-4444-8444-444444444441";

async function assertWcagAA(page: Page) {
  await page.addScriptTag({ content: axe.source });
  const results = await page.evaluate(async () => {
    // @ts-expect-error axe injected on window
    return await window.axe.run(document, {
      runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag22aa"] },
    });
  });
  expect(results.violations, JSON.stringify(results.violations, null, 2)).toEqual([]);
}

function makeCase(overrides: Record<string, unknown> = {}) {
  return {
    id: CASE_1_ID,
    version: 1,
    public_reference: "HD-13012026A1",
    kind: "booking_issue",
    priority: "urgent",
    status: "pending",
    delivery_status: "failed",
    contact_claimed: false,
    contact_evidence: null,
    summary: "تعذر إتمام حجز موعد أثناء توقف المساعد الآلي — يرجى التواصل الهاتفي",
    masked: false,
    viewer_mode: "staff",
    clinic_id: CLINIC_ID,
    branch_id: BRANCH_ID,
    clinic_labels: { ar: "عيادة النيل", en: "Nile Clinic" },
    branch_labels: { ar: "فرع مدينة نصر", en: "Nasr City Branch" },
    appointment_id: null,
    appointment_reference: "CD-1301202601",
    patient_display_name: "سلمى خالد",
    assigned_to: "staff-1",
    assigned_owner_name: "ندى مصطفى",
    escalated_to: "mgr-1",
    escalated_to_name: "طارق شريف",
    escalated_at: "2026-12-29T08:15:00Z",
    due_at: "2026-12-29T08:00:00Z",
    is_overdue: true,
    closed_at: null,
    fallback_contact: "اتصل مباشرة باستقبال فرع النيل على +20227351111 (9 ص – 9 م بتوقيت القاهرة)",
    fallback_contacts: {
      ar: "اتصل مباشرة باستقبال فرع النيل على +20227351111 (9 ص – 9 م بتوقيت القاهرة)",
      en: "Call Nile Branch reception directly at +20227351111 (09:00–21:00 Cairo time)",
    },
    staffed_hours: { tz: "Africa/Cairo", days: ["sat", "sun", "mon", "tue", "wed", "thu"], open: "09:00", close: "21:00" },
    active_grant: null,
    grants: [],
    replies: [
      {
        id: "r1",
        sequence: 1,
        visible_sequence: 1,
        audience: "requester",
        author_role: "system",
        body: "تم حفظ الحالة برقم متابعة وتعيين مسؤول وموعد استجابة. هذا حفظ للحالة فقط ولا يعني أنه تم التواصل مع المريض بعد.",
        created_at: "2026-12-29T07:45:00Z",
      },
      {
        id: "r2",
        sequence: 2,
        visible_sequence: null,
        audience: "internal",
        author_role: "staff",
        body: "ملاحظة داخلية: تم فحص جدول د. كريم ولا يوجد تضارب.",
        created_at: "2026-12-29T07:55:00Z",
      },
    ],
    created_at: "2026-12-29T07:45:00Z",
    updated_at: "2026-12-29T07:55:00Z",
    ...overrides,
  };
}

test("US1 & US2 ar-EG RTL 320px: R05 handoff queue distinguishes Saved vs Delivery failed, shows fallback contact & separates internal notes", async ({
  page,
}, testInfo) => {
  await page.setViewportSize({ width: 320, height: 820 });

  const cases = [
    makeCase(),
    makeCase({
      id: CASE_2_ID,
      public_reference: "HD-13012026B2",
      status: "acknowledged",
      delivery_status: "saved",
      is_overdue: false,
      escalated_to: null,
      escalated_to_name: null,
      summary: "طلب تعديل موعد كشف باطنة لصباح الغد",
    }),
  ];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    if (url.pathname === "/api/v1/support/cases" && req.method() === "GET") {
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ items: cases, generated_at: "2026-12-29T08:30:00Z" }) });
      return;
    }
    if (url.pathname.endsWith("/handoffs") && req.method() === "POST") {
      const body = req.postDataJSON();
      if (String(body.summary).includes("503")) {
        await route.fulfill({
          status: 503,
          contentType: "application/json",
          body: JSON.stringify({
            error: { code: "unavailable", message: "تعذر حفظ طلب الدعم حالياً ولم يتم إنشاء رقم متابعة؛ يرجى التواصل مباشرة عبر الرقم المعتمد." },
            fallback_contact_ar: "اتصل مباشرة باستقبال فرع النيل على +20227351111",
            fallback_contact_en: "Call Nile Branch reception directly at +20227351111",
            request_id: "req-503",
          }),
        });
        return;
      }
      const created = makeCase({
        id: "new-case-id",
        public_reference: "HD-NEW9990001",
        summary: body.summary,
        delivery_status: "saved",
        status: "pending",
        is_overdue: false,
        escalated_to: null,
        escalated_to_name: null,
      });
      cases.unshift(created);
      await route.fulfill({ status: 201, contentType: "application/json", body: JSON.stringify({ replayed: false, case: created }) });
      return;
    }
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ items: [] }) });
  });

  await page.goto(`/work/handoffs?lang=ar-EG&clinic=${CLINIC_ID}&branch=${BRANCH_ID}`);
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("قائمة التحويلات");
  await expect(page.getByText("+20227351111")).toBeVisible();
  await expect(page.getByText("تعذر الإشعار").first()).toBeVisible();
  await expect(page.getByText("ملاحظة داخلية للفريق فقط — مخفية عن المريض")).toBeVisible();
  await expect(page.getByText("لم يُسجَّل تواصل مع المريض بعد")).toBeVisible();

  await assertWcagAA(page);
  await page.screenshot({ path: testInfo.outputPath("r05-ar-320.png"), fullPage: true });

  // Verify 503 persistence failure shows direct contact and zero fake ticket ID
  await page.locator("textarea").first().fill("محاكاة عطل 503");
  await page.getByRole("button", { name: "حفظ الحالة وتعيين مسؤول" }).click();
  await expect(page.getByRole("alert")).toContainText("لم يتم إنشاء رقم متابعة");
  await expect(page.getByRole("alert")).toContainText("+20227351111");

  // Verify no horizontal overflow at 320px
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(4);
});

test("US3 en-EG LTR 1280px: S01 support grant unlocks scoped fields and closing/revoking immediately restores masked view", async ({
  page,
}, testInfo) => {
  await page.setViewportSize({ width: 1280, height: 900 });

  let grantActive = false;
  let closed = false;

  function currentCase() {
    if (grantActive && !closed) {
      return makeCase({
        masked: false,
        viewer_mode: "support_granted",
        patient_display_name: "Salma Khaled",
        appointment_reference: "CD-1301202601",
        summary: "Failed booking while assistant offline — needs slot check",
        status: "acknowledged",
        delivery_status: "saved",
        active_grant: {
          id: GRANT_1_ID,
          user_id: "support-op-1",
          approver_id: "super-admin-1",
          scope: { verbs: ["read_case_fields"], fields: ["patient_display_name", "appointment_reference"] },
          reason: "Verify booking failure reference",
          expires_at: "2026-12-29T09:00:00Z",
        },
        replies: [
          {
            id: "r1",
            sequence: 1,
            visible_sequence: 1,
            audience: "requester",
            author_role: "system",
            body: "Case saved with durable owner and due time.",
            created_at: "2026-12-29T08:00:00Z",
          },
          {
            id: "r2",
            sequence: 2,
            visible_sequence: null,
            audience: "internal",
            author_role: "staff",
            body: "Internal note: confirm slot hold with branch shift manager.",
            created_at: "2026-12-29T08:05:00Z",
          },
        ],
      });
    }
    return makeCase({
      masked: true,
      viewer_mode: "support_masked",
      patient_display_name: "S***",
      appointment_reference: null,
      summary: "[Masked — active independent support grant required]",
      status: closed ? "resolved" : "acknowledged",
      delivery_status: "saved",
      active_grant: null,
      replies: [],
    });
  }

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    if (url.pathname === "/api/v1/support/cases" && req.method() === "GET") {
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ items: [currentCase()], generated_at: "2026-12-29T08:30:00Z" }) });
      return;
    }
    if (url.pathname === `/api/v1/support/cases/${CASE_1_ID}` && req.method() === "GET") {
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(currentCase()) });
      return;
    }
    if (url.pathname === `/api/v1/support/cases/${CASE_1_ID}/access` && req.method() === "POST") {
      grantActive = true;
      await route.fulfill({
        status: 201,
        contentType: "application/json",
        body: JSON.stringify({ replayed: false, grant: currentCase().active_grant }),
      });
      return;
    }
    if (url.pathname === `/api/v1/support/grants/${GRANT_1_ID}/revoke` && req.method() === "POST") {
      grantActive = false;
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ grant_id: GRANT_1_ID, revoked_at: "2026-12-29T08:40:00Z" }) });
      return;
    }
    if (url.pathname === `/api/v1/support/cases/${CASE_1_ID}` && req.method() === "PATCH") {
      closed = true;
      grantActive = false;
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ replayed: false, revoked_grants: 1, case: currentCase() }) });
      return;
    }
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ items: [] }) });
  });

  await page.goto(`/admin/support?lang=en-EG&clinic=${CLINIC_ID}&branch=${BRANCH_ID}`);
  await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
  await expect(page.getByText("This case view is masked")).toBeVisible();
  await expect(page.getByText("Salma Khaled")).toHaveCount(0);

  // Issue independent temporary grant
  await page.getByLabel("Written justification").fill("Investigate booking reference mismatch");
  await page.getByRole("button", { name: "Approve scoped grant" }).click();
  await expect(page.getByText("Salma Khaled")).toBeVisible();
  await expect(page.getByText("CD-1301202601")).toBeVisible();
  await expect(page.getByText("Internal staff note — hidden from patient")).toBeVisible();
  await assertWcagAA(page);
  await page.screenshot({ path: testInfo.outputPath("s01-granted-en-1280.png"), fullPage: true });

  // Close case -> grant immediately revoked and next view is strictly masked
  await page.getByRole("button", { name: "Close case & revoke grants" }).click();
  await expect(page.getByText("This case view is masked")).toBeVisible();
  await expect(page.getByText("Salma Khaled")).toHaveCount(0);
  await expect(page.getByText("CD-1301202601")).toHaveCount(0);
  await assertWcagAA(page);
  await page.screenshot({ path: testInfo.outputPath("s01-masked-after-close-en-1280.png"), fullPage: true });
});

test("A01/A11/A10/R06/R07 ar-EG RTL 768px + 200% zoom + forced-colors: masked overview, AI vs booking health & notices", async ({
  page,
}, testInfo) => {
  await page.setViewportSize({ width: 768, height: 900 });

  await page.route("**/api/v1/**", async (route) => {
    const url = new URL(route.request().url());
    if (url.pathname === "/api/v1/admin/overview") {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          masked: true,
          aggregates: {
            pending_verifications: 3,
            active_clinics: 12,
            suspended_clinics: 1,
            open_support_cases: 5,
            overdue_support_cases: 2,
            failed_delivery_cases: 1,
            active_support_grants: 1,
            open_privacy_requests: 2,
          },
          linked_surfaces: [
            { code: "A02", path: "/admin/clinics" },
            { code: "A03", path: "/admin/doctors" },
            { code: "A13", path: "/admin/privacy" },
            { code: "S01", path: "/admin/support" },
          ],
          generated_at: "2026-12-29T08:30:00Z",
        }),
      });
      return;
    }
    if (url.pathname === "/api/v1/admin/health") {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          components: {
            database: { status: "operational" },
            booking_authority: { status: "operational" },
            ai_assistant: { status: "degraded" },
            notification_worker: { status: "warning", queued: 2, failed: 1, exhausted: 0 },
            outbox: { ready: 3, dead: 0 },
          },
          incidents: [
            { code: "ai_assistant_unavailable", component: "ai_assistant", severity: "warning", booking_impacted: false },
          ],
          generated_at: "2026-12-29T08:30:00Z",
        }),
      });
      return;
    }
    if (url.pathname === "/api/v1/admin/settings/flags") {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          items: [{ id: "f1", version: 1, clinic_id: null, key: "pilot.ai_assistant", enabled: false, audience: {}, expires_at: null, changed_by: "admin-1" }],
          generated_at: "2026-12-29T08:30:00Z",
        }),
      });
      return;
    }
    if (url.pathname.endsWith("/alerts")) {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          clinic_id: CLINIC_ID,
          branch_id: BRANCH_ID,
          roles: ["clinic_manager"],
          routing: {
            fallback_contact_ar: "اتصل بفرع النيل +20227351111",
            fallback_contact_en: "Call Nile Branch +20227351111",
            staffed_hours: { tz: "Africa/Cairo", days: ["sat"], open: "09:00", close: "21:00" },
          },
          items: [
            {
              id: "n1",
              ticket_id: CASE_1_ID,
              ticket_reference: "HD-13012026A1",
              appointment_id: null,
              channel: "in_app",
              template: "support.case_overdue_escalation",
              status: "failed",
              attempts: 1,
              provider_ref: null,
              error_code: "delivery_unavailable",
              read_at: null,
              deliver_at: "2026-12-29T08:15:00Z",
              created_at: "2026-12-29T08:15:00Z",
            },
          ],
          generated_at: "2026-12-29T08:30:00Z",
        }),
      });
      return;
    }
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ items: [], generated_at: "2026-12-29T08:30:00Z" }) });
  });

  await page.goto(`/admin?lang=ar-EG&clinic=${CLINIC_ID}&branch=${BRANCH_ID}`);
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("نظرة عامة للمنصة");
  await expect(page.getByRole("link", { name: /A02/ })).toBeVisible();
  await expect(page.getByRole("link", { name: /A03/ })).toBeVisible();
  await expect(page.getByRole("link", { name: /A13/ })).toBeVisible();
  await assertWcagAA(page);
  await page.screenshot({ path: testInfo.outputPath("a01-ar-768.png"), fullPage: true });

  // Navigate to A11 Health & verify AI outage is clearly distinguished from operational booking
  await page.getByRole("link", { name: /الصحة والتنبيهات/ }).click();
  await expect(page.getByText("المساعد الآلي متوقف حالياً، ولكن محرك الحجز المباشر")).toBeVisible();
  await assertWcagAA(page);
  await page.screenshot({ path: testInfo.outputPath("a11-ar-768.png"), fullPage: true });

  // Navigate to R07 Internal notices & verify 200% text zoom + forced-colors
  await page.getByRole("link", { name: /الإشعارات الداخلية/ }).click();
  await expect(page.getByText("HD-13012026A1")).toBeVisible();
  await page.evaluate(() => {
    document.documentElement.style.fontSize = "200%";
  });
  await page.emulateMedia({ forcedColors: "active" });
  await assertWcagAA(page);
});
