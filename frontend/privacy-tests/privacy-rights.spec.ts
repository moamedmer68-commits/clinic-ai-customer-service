import { expect, test, type Page } from "@playwright/test";
import axe from "axe-core";

async function scanAxe(page: Page) {
  await page.addScriptTag({ content: axe.source });
  const result = await page.evaluate(async () => {
    const engine = (window as unknown as { axe: typeof axe }).axe;
    return engine.run({ runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } });
  });
  expect(result.violations.map((v) => v.id)).toEqual([]);
}

function makeConsents(remindersDecision: "granted" | "withdrawn") {
  return {
    subject_user_id: "user-a",
    patient_id: "pat-a",
    required_purposes: [
      {
        purpose: "terms",
        required: true,
        labels: { ar: "الشروط والأحكام الأساسية", en: "Core terms of service" },
        descriptions: { ar: "مطلوب لتشغيل الحساب وتأكيد المواعيد.", en: "Required to operate your account and confirm visits." },
        decision: "granted",
        policy_version: "2026-12-v1",
        effective_at: "2026-12-20T09:00:00Z",
      },
      {
        purpose: "privacy",
        required: true,
        labels: { ar: "سياسة الخصوصية الأساسية", en: "Core privacy notice" },
        descriptions: { ar: "مطلوب لمعالجة بيانات حسابك وحقوق الخصوصية.", en: "Required to process your account and privacy rights." },
        decision: "granted",
        policy_version: "2026-12-v1",
        effective_at: "2026-12-20T09:00:00Z",
      },
    ],
    optional_purposes: [
      {
        purpose: "reminders",
        required: false,
        labels: { ar: "تذكيرات المواعيد (اختياري)", en: "Appointment reminders (optional)" },
        descriptions: { ar: "رسائل تذكير قبل الموعد. يمكنك سحب الموافقة في أي وقت.", en: "Reminder messages before visits. You may withdraw at any time." },
        decision: remindersDecision,
        policy_version: "2026-12-v1",
        effective_at: "2026-12-28T09:00:00Z",
      },
      {
        purpose: "clinic_updates",
        required: false,
        labels: { ar: "تحديثات العيادات (اختياري)", en: "Clinic updates (optional)" },
        descriptions: { ar: "إشعارات عامة من العيادات حول المواعيد والخدمات الجديدة.", en: "General updates from clinics about hours and services." },
        decision: "withdrawn",
        policy_version: "2026-12-v1",
        effective_at: null,
      },
    ],
    history: [],
  };
}

function makeErasureLedger(released = false) {
  const holdState = released ? "released_eligible" : "restricted_by_hold";
  return [
    { id: "l1", copy_path: "live_db", copy_state: holdState, owner_role: "platform_privacy_officer", hold_id: released ? null : "hold-1", next_review_at: released ? null : "2027-03-31T08:00:00Z", reason: released ? "Legal hold released; eligible for purge." : "PII erased; matching invoice hold restricted." },
    { id: "l2", copy_path: "replicas", copy_state: holdState, owner_role: "platform_database_owner", hold_id: released ? null : "hold-1", next_review_at: released ? null : "2027-03-31T08:00:00Z", reason: "Replica reflects primary erasure." },
    { id: "l3", copy_path: "search_indexes", copy_state: "erased", owner_role: "platform_search_owner", hold_id: null, next_review_at: null, reason: "Index entries tombstoned." },
    { id: "l4", copy_path: "delivery_queues", copy_state: "erased", owner_role: "platform_messaging_owner", hold_id: null, next_review_at: null, reason: "Pending sends cancelled." },
    { id: "l5", copy_path: "files", copy_state: "erased", owner_role: "platform_storage_owner", hold_id: null, next_review_at: null, reason: "Owned files purged and tombstoned." },
    { id: "l6", copy_path: "exports", copy_state: "erased", owner_role: "platform_privacy_officer", hold_id: null, next_review_at: null, reason: "Prior exports wiped and tombstoned." },
    { id: "l7", copy_path: "backup_restore", copy_state: released ? "replayed_denied" : "restricted_by_hold", owner_role: "platform_recovery_owner", hold_id: released ? null : "hold-1", next_review_at: released ? null : "2027-03-31T08:00:00Z", reason: "Tombstones registered for T17 replay." },
  ];
}

test("P12 Arabic RTL 320px: separated consents, attributable correction, step-up prompt, single-use export & zero overflow", async ({ page }, info) => {
  await page.setViewportSize({ width: 320, height: 820 });

  let reminders: "granted" | "withdrawn" = "granted";
  let stepUpDone = false;
  let downloaded = false;
  const requests: Array<Record<string, unknown>> = [
    {
      id: "req-export-1",
      version: 2,
      public_reference: "PR-1122334455",
      user_id: "user-a",
      patient_id: "pat-a",
      kind: "export",
      status: "ready",
      details: {},
      due_at: "2027-01-28T10:00:00Z",
      verified_at: "2026-12-29T08:00:00Z",
      result_file_id: "file-export-1",
      download_available: true,
      download_expires_at: "2026-12-30T08:00:00Z",
      download_consumed_at: null,
      partial_result: {},
      decision_reason: "Verified export ready",
      appeal_path: "/me/help?topic=privacy_appeal",
      reviewer_id: "admin-1",
      closed_at: null,
      created_at: "2026-12-29T08:00:00Z",
      updated_at: "2026-12-29T08:05:00Z",
      erasure_ledger: [],
    },
  ];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const path = url.pathname;
    if (path === "/api/v1/me/consents" && req.method() === "GET") {
      return route.fulfill({ json: makeConsents(reminders) });
    }
    if (path === "/api/v1/me/consents" && req.method() === "POST") {
      const body = req.postDataJSON();
      if (body.purpose === "reminders") reminders = body.decision;
      return route.fulfill({ status: 201, json: { consent_id: "c-new", ...body } });
    }
    if (path === "/api/v1/me/contact-correction" && req.method() === "POST") {
      return route.fulfill({
        status: 200,
        json: { request_reference: "PR-9988776655", corrected_fields: ["phone"], optional_consents_preserved: { reminders } },
      });
    }
    if (path === "/api/v1/me/privacy-requests" && req.method() === "GET") {
      return route.fulfill({
        json: {
          items: requests.map((item) => item.id === "req-export-1"
            ? { ...item, download_available: !downloaded, download_consumed_at: downloaded ? "2026-12-29T10:15:00Z" : null }
            : item),
        },
      });
    }
    if (path === "/api/v1/me/privacy-requests" && req.method() === "POST") {
      if (!stepUpDone) {
        return route.fulfill({ status: 403, json: { error: { code: "mfa_required", message: "يلزم تأكيد هويتك من جديد." } } });
      }
      const body = req.postDataJSON();
      const created = {
        id: "req-erasure-1",
        version: 1,
        public_reference: "PR-5544332211",
        user_id: "user-a",
        patient_id: "pat-a",
        kind: body.kind,
        status: "submitted",
        details: {},
        due_at: "2027-01-28T10:00:00Z",
        verified_at: "2026-12-29T10:10:00Z",
        result_file_id: null,
        download_available: false,
        download_expires_at: null,
        download_consumed_at: null,
        partial_result: {},
        decision_reason: null,
        appeal_path: "/me/help?topic=privacy_appeal",
        reviewer_id: null,
        closed_at: null,
        created_at: "2026-12-29T10:10:00Z",
        updated_at: "2026-12-29T10:10:00Z",
        erasure_ledger: [],
      };
      requests.unshift(created);
      return route.fulfill({ status: 202, json: { privacy_request: created } });
    }
    if (path === "/api/v1/auth/mfa/verify" && req.method() === "POST") {
      stepUpDone = true;
      return route.fulfill({ json: { verified: true } });
    }
    if (path === "/api/v1/files/file-export-1" && req.method() === "GET") {
      if (downloaded) {
        return route.fulfill({ status: 410, json: { error: { code: "expired", message: "رابط التحميل اتستخدم قبل كده." } } });
      }
      downloaded = true;
      return route.fulfill({
        json: {
          file_id: "file-export-1",
          public_reference: "PR-1122334455",
          consumed_at: "2026-12-29T10:15:00Z",
          archive: { subject: { display_name: "أحمد طارق" }, appointments: [] },
        },
      });
    }
    return route.fulfill({ status: 404, json: { error: { code: "not_found", message: "Not found" } } });
  });

  await page.goto("/me/privacy?lang=ar-EG");
  await expect(page.locator("html, .pr-shell").last()).toHaveAttribute("dir", "rtl");
  await expect(page.getByRole("heading", { level: 1, name: "الخصوصية وحقوق البيانات" })).toBeVisible();

  // Withdraw optional reminders consent.
  const remindersCard = page.locator('[data-purpose="reminders"]');
  await remindersCard.getByRole("button", { name: "سحب الموافقة" }).click();
  await expect(remindersCard.getByText("مسحوبة")).toBeVisible();

  // Attributable contact correction preserves withdrawn reminders.
  await page.getByLabel(/رقم الهاتف/).fill("+201099887766");
  await page.getByLabel(/سبب التصحيح/).fill("تصحيح خطأ إملائي في رقم الموبايل");
  await page.getByRole("button", { name: "حفظ تصحيح البيانات" }).click();
  await expect(page.locator("#privacy-main").getByText(/PR-9988776655/)).toBeVisible();
  await expect(page.locator('[aria-live="polite"]')).toContainText("PR-9988776655");
  await expect(remindersCard.getByText("مسحوبة")).toBeVisible();

  // Single-use download transitions to consumed/reissue state.
  await page.getByRole("button", { name: /تحميل النسخة/ }).click();
  await expect(page.getByRole("button", { name: /إعادة إصدار الرابط/ })).toBeVisible();

  // Request erasure triggers step-up verification prompt -> verifies -> submits 202.
  await page.getByRole("button", { name: "طلب مسح بياناتي" }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.getByLabel("رمز التحقق").fill("123456");
  await page.getByRole("button", { name: "تأكيد والمتابعة" }).click();
  await expect(page.locator("#privacy-main").getByText("PR-5544332211", { exact: true })).toBeVisible();

  // Check zero horizontal overflow at 320px & 0 axe-core WCAG 2.2 AA violations.
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);
  await scanAxe(page);

  await page.screenshot({ path: info.outputPath("p12-ar-EG-320.png"), fullPage: true });
});

test("P12 & A13 English LTR 1280px: retained-hold explanation, review queue, T17 replay & PII-free audit", async ({ page }, info) => {
  await page.setViewportSize({ width: 1280, height: 900 });

  let replayed = false;
  const adminReq = {
    id: "req-erasure-2",
    version: 2,
    public_reference: "PR-7788990011",
    user_id: "user-a",
    patient_id: "pat-a",
    kind: "erasure",
    status: "partially_completed",
    details: {},
    due_at: "2027-01-28T10:00:00Z",
    verified_at: "2026-12-29T08:00:00Z",
    result_file_id: null,
    download_available: false,
    download_expires_at: null,
    download_consumed_at: null,
    partial_result: {
      active_visits_protected: 1,
      care_continuity_en: "Active confirmed visits remain coordinated through clinic staff while self-service access is revoked.",
      care_continuity_ar: "تستمر رعاية المواعيد المؤكدة النشطة من خلال فريق العيادة رغم إيقاف الدخول الذاتي.",
      retained_items: [
        {
          hold_id: "hold-1",
          resource_type: "invoice",
          resource_id: "inv-001",
          authority_ref: "TAX-EG-2026-001",
          scope_reason: "Statutory 5-year tax invoice preservation",
          review_at: "2027-03-31T08:00:00Z",
          explanation_en: "Retained under active legal hold (TAX-EG-2026-001) for invoice only; credentials, reminders, and staff browsing remain disabled.",
          explanation_ar: "تم الاحتفاظ بالسجل مؤقتاً بموجب حجز قانوني (TAX-EG-2026-001) للفاتورة فقط.",
        },
      ],
    },
    decision_reason: "Approved erasure with active visit continuity and invoice hold",
    appeal_path: "/me/help?topic=privacy_appeal",
    reviewer_id: "admin-1",
    closed_at: "2026-12-29T09:00:00Z",
    created_at: "2026-12-29T08:00:00Z",
    updated_at: "2026-12-29T09:00:00Z",
    active_legal_holds_count: 1,
    active_visits_count: 1,
    erasure_ledger: makeErasureLedger(false),
  };

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname;
    if (path === "/api/v1/me/consents") return route.fulfill({ json: makeConsents("withdrawn") });
    if (path === "/api/v1/me/privacy-requests") return route.fulfill({ json: { items: [adminReq] } });
    if (path === "/api/v1/admin/privacy/requests") return route.fulfill({ json: { items: [adminReq] } });
    if (path === "/api/v1/admin/privacy/holds") {
      return route.fulfill({
        json: {
          items: [
            {
              id: "hold-1",
              version: 1,
              clinic_id: "clinic-a",
              subject_user_id: "user-a",
              resource_type: "invoice",
              resource_id: "11111111-1111-1111-1111-111111111111",
              authority_ref: "TAX-EG-2026-001",
              scope_reason: "Statutory 5-year tax invoice preservation",
              authorized_by: "admin-1",
              active: true,
              review_at: "2027-03-31T08:00:00Z",
              released_at: null,
              release_reason: null,
              created_at: "2026-12-29T07:00:00Z",
            },
          ],
        },
      });
    }
    if (path === "/api/v1/admin/privacy/retention-rules") {
      return route.fulfill({
        json: {
          d04_production_purge_blocked: true,
          d04_notice_en: "Production automated expiry schedules remain blocked until Risk Register decision D04 approves each retention class and region.",
          d04_notice_ar: "جداول المسح التلقائي الإنتاجية متوقفة حتى اعتماد قرار D04.",
          items: [
            {
              id: "rule-1",
              clinic_id: null,
              class: "billing_invoice",
              purpose: "egypt_tax_record",
              days: 1825,
              disposition: "archive_restricted",
              d04_approved: false,
              valid_from: "2026-12-29T00:00:00Z",
              valid_until: null,
            },
          ],
        },
      });
    }
    if (path === "/api/v1/admin/privacy/tombstones/replay") {
      replayed = true;
      return route.fulfill({
        json: {
          replayed_tombstones: 6,
          files_repurged: 2,
          exports_rewiped: 1,
          retained_under_hold: [{ resource_type: "invoice", resource_id: "inv-001", authority_ref: "TAX-EG-2026-001" }],
        },
      });
    }
    if (path === "/api/v1/admin/privacy/audit") {
      return route.fulfill({
        json: {
          items: [
            { id: "a1", created_at: "2026-12-29T09:00:00Z", actor_id: "admin-1", action: "privacy_erasure_execute", resource_type: "privacy_request", resource_id: "req-erasure-2", result: "allow", reason_code: "authorized", request_id: "req-1" },
            ...(replayed ? [{ id: "a2", created_at: "2026-12-29T09:05:00Z", actor_id: "admin-1", action: "privacy_tombstone_replay", resource_type: "erasure_tombstone", resource_id: null, result: "allow", reason_code: "authorized", request_id: "req-2" }] : []),
          ],
        },
      });
    }
    return route.fulfill({ status: 404, json: {} });
  });

  // Verify P12 English view first (appeal path + retained hold explanation + active care).
  await page.goto("/me/privacy?lang=en-EG");
  await expect(page.getByText("TAX-EG-2026-001", { exact: true })).toBeVisible();
  await expect(page.getByText(/Active care continuity/)).toBeVisible();
  await expect(page.getByRole("link", { name: /Appeal or ask privacy support/ })).toBeVisible();
  await scanAxe(page);

  // Switch via top nav to A13 Privacy governance.
  await page.getByRole("link", { name: "Privacy governance" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Privacy & retention governance" })).toBeVisible();
  await expect(page.getByText(/No immediate blind purge/)).toBeVisible();
  await expect(page.getByText(/D04 pending/)).toBeVisible();

  await page.getByRole("button", { name: /Replay restore tombstones/ }).click();
  await expect(page.locator("#privacy-main").getByText(/Tombstones replayed: 6/)).toBeVisible();
  await scanAxe(page);

  await page.screenshot({ path: info.outputPath("a13-en-EG-1280.png"), fullPage: true });
});

test("A13 Arabic RTL 768px: hold release, 7-path erasure ledger, forced-colors and 200% text scaling", async ({ page }, info) => {
  await page.setViewportSize({ width: 768, height: 900 });

  let holdReleased = false;
  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname;
    if (path === "/api/v1/admin/privacy/requests") {
      return route.fulfill({
        json: {
          items: [
            {
              id: "req-erasure-3",
              version: holdReleased ? 3 : 2,
              public_reference: "PR-3344556677",
              user_id: "user-a",
              patient_id: "pat-a",
              kind: "erasure",
              status: holdReleased ? "completed" : "partially_completed",
              details: {},
              due_at: "2027-01-28T10:00:00Z",
              verified_at: "2026-12-29T08:00:00Z",
              result_file_id: null,
              download_available: false,
              download_expires_at: null,
              download_consumed_at: null,
              partial_result: { active_visits_protected: 1, retained_items: [] },
              decision_reason: "تم تنفيذ المسح مع حماية الموعد النشط والحجز الضريبي",
              appeal_path: "/me/help?topic=privacy_appeal",
              reviewer_id: "admin-1",
              closed_at: "2026-12-29T09:00:00Z",
              created_at: "2026-12-29T08:00:00Z",
              updated_at: "2026-12-29T09:00:00Z",
              active_legal_holds_count: holdReleased ? 0 : 1,
              active_visits_count: 1,
              erasure_ledger: makeErasureLedger(holdReleased),
            },
          ],
        },
      });
    }
    if (path === "/api/v1/admin/privacy/holds") {
      return route.fulfill({
        json: {
          items: [
            {
              id: "hold-1",
              version: holdReleased ? 2 : 1,
              clinic_id: "clinic-a",
              subject_user_id: "user-a",
              resource_type: "invoice",
              resource_id: "11111111-1111-1111-1111-111111111111",
              authority_ref: "TAX-EG-2026-001",
              scope_reason: "حفظ الفاتورة الضريبية بموجب القانون لمدة 5 سنوات",
              authorized_by: "admin-1",
              active: !holdReleased,
              review_at: "2027-03-31T08:00:00Z",
              released_at: holdReleased ? "2026-12-29T10:30:00Z" : null,
              release_reason: holdReleased ? "انتهاء الفحص الضريبي" : null,
              created_at: "2026-12-29T07:00:00Z",
            },
          ],
        },
      });
    }
    if (path === "/api/v1/admin/privacy/holds/hold-1/release" && req.method() === "POST") {
      holdReleased = true;
      return route.fulfill({ json: { legal_hold: { id: "hold-1", active: false } } });
    }
    if (path === "/api/v1/admin/privacy/retention-rules") {
      return route.fulfill({
        json: {
          d04_production_purge_blocked: true,
          d04_notice_en: "Blocked pending D04.",
          d04_notice_ar: "جداول المسح التلقائي الإنتاجية متوقفة حتى اعتماد قرار D04 لكل فئة بيانات والمنطقة القانونية.",
          items: [],
        },
      });
    }
    if (path === "/api/v1/admin/privacy/audit") {
      return route.fulfill({
        json: {
          items: [
            { id: "a1", created_at: "2026-12-29T09:00:00Z", actor_id: "admin-1", action: "privacy_hold_create", resource_type: "legal_hold", resource_id: "hold-1", result: "allow", reason_code: "authorized", request_id: "req-1" },
          ],
        },
      });
    }
    return route.fulfill({ status: 404, json: {} });
  });

  await page.goto("/admin/privacy?lang=ar-EG");
  await expect(page.getByRole("heading", { level: 1, name: "حوكمة الخصوصية والاحتفاظ بالبيانات" })).toBeVisible();
  await expect(page.getByText("سجل المسح لكل نسخة (7 مسارات)")).toBeVisible();
  await expect(page.getByText("TAX-EG-2026-001")).toBeVisible();
  await scanAxe(page);

  await page.screenshot({ path: info.outputPath("a13-hold-erasure-ar-EG-768.png"), fullPage: true });

  // Release the hold & confirm ledger transitions to released_eligible.
  await page.getByLabel("سبب فك الحجز").fill("انتهاء الفحص الضريبي الرسمي");
  await page.getByRole("button", { name: "فك الحجز وإعادة التقييم" }).click();
  await expect(page.getByText("تم فك الحجز — مؤهل للمعالجة").first()).toBeVisible();

  // Verify 200% text scaling & forced-colors maintain zero horizontal overflow.
  await page.emulateMedia({ forcedColors: "active" });
  await page.addStyleTag({ content: "html { font-size: 200% !important; }" });
  const overflow200 = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow200).toBeLessThanOrEqual(2);
});
