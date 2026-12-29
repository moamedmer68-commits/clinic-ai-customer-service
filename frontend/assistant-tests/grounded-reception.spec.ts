import { expect, test, type Page } from "@playwright/test";
import axe from "axe-core";
import path from "node:path";

const CLINIC_A = "11111111-1111-4111-8111-111111111111";
const CLINIC_B = "22222222-2222-4222-8222-222222222222";
const BRANCH_A1 = "33333333-3333-4333-8333-333333333333";
const BRANCH_A2 = "44444444-4444-4444-8444-444444444444";
const SHOTS_DIR = path.resolve("test-results", "grounded-reception");

const clinicPage = {
  items: [
    { id: CLINIC_A, name: { ar: "عيادة النيل التخصصية", en: "Nile Specialty Clinic" } },
    { id: CLINIC_B, name: { ar: "عيادة المعادي التخصصية", en: "Maadi Specialty Clinic" } },
  ],
  next_cursor: null,
};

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

test("US1 & US2 ar-EG RTL 320px: P09 grounded fee citation, live proposal card, manual fallback & 200% zoom", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 820 });

  let convVersion = 1;
  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const p = url.pathname;

    if (p === "/api/v1/directory/clinics") {
      await route.fulfill({ json: clinicPage });
      return;
    }

    if (p === `/api/v1/clinics/${CLINIC_A}/conversations` && req.method() === "POST") {
      await route.fulfill({
        status: 201,
        contentType: "application/json",
        body: JSON.stringify({
          conversation: {
            id: "conv-a1",
            version: 1,
            clinic_id: CLINIC_A,
            clinic_labels: { ar: "عيادة النيل التخصصية", en: "Nile Specialty Clinic" },
            branch_id: BRANCH_A2,
            locale: "ar-EG",
            title: "عيادة النيل التخصصية",
            status: "active",
            last_active_at: "2026-12-29T10:00:00Z",
          },
          invalidated_prior_proposals: 0,
          branches: [
            { id: BRANCH_A1, code: "nile", labels: { ar: "فرع النيل", en: "Nile Branch" }, public_phone: "+20227350011", tz: "Africa/Cairo" },
            { id: BRANCH_A2, code: "zamalek", labels: { ar: "فرع الزمالك", en: "Zamalek Branch" }, public_phone: "+20227350014", tz: "Africa/Cairo" },
          ],
          fallback_contact: {
            clinic_id: CLINIC_A,
            phone: "+20227350014",
            handoff_target: "clinic_reception_desk",
            support_hours: "09:00-21:00 Africa/Cairo",
          },
          receptionist_enabled: true,
          proposals_enabled: true,
          messages: [],
          pending_action: null,
        }),
      });
      return;
    }

    if (p === `/api/v1/clinics/${CLINIC_A}/conversations/conv-a1/messages` && req.method() === "POST") {
      const body = req.postDataJSON() as { body: string };
      convVersion += 1;
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          conversation: {
            id: "conv-a1",
            version: convVersion,
            clinic_id: CLINIC_A,
            branch_id: BRANCH_A2,
            locale: "ar-EG",
            title: "عيادة النيل التخصصية",
            status: "active",
            last_active_at: "2026-12-29T10:02:00Z",
          },
          user_message: { id: "m-u1", sequence: 1, role: "user", body: body.body },
          assistant_message: {
            id: "m-a1",
            sequence: 2,
            role: "assistant",
            body:
              "الأسعار الفعلية الحالية ليوم 2026-12-30 بتوقيت القاهرة (Africa/Cairo):\n" +
              "- د. أحمد منصور — فرع الزمالك: 300.00 ج.م (أقرب موعد متاح 2026-12-30 15:00 Africa/Cairo)\n" +
              "مقترح جاهز للمراجعة ولم يتم تنفيذ أي تغيير بعد.",
            source_refs: [
              { source_key: "zamalek-fee-policy-ar", title: "سياسة الكشف والأسعار - فرع الزمالك", revision: 2 },
            ],
          },
          citations: [
            { source_key: "zamalek-fee-policy-ar", title: "سياسة الكشف والأسعار - فرع الزمالك", revision: 2 },
          ],
          candidates: [],
          pending_action: {
            id: "act-1",
            version: 1,
            expected_version: 1,
            clinic_id: CLINIC_A,
            branch_id: BRANCH_A2,
            conversation_id: "conv-a1",
            conversation_version: convVersion,
            operation: "book",
            slot_id: "slot-1",
            policy_version: 1,
            quote: {
              clinic_labels: { ar: "عيادة النيل التخصصية", en: "Nile Specialty Clinic" },
              branch_labels: { ar: "فرع الزمالك", en: "Zamalek Branch" },
              doctor_labels: { ar: "د. أحمد منصور", en: "Dr. Ahmed Mansour" },
              local_day: "2026-12-30",
              local_time: "15:00",
              tz: "Africa/Cairo",
              amount_minor: 30000,
              currency: "EGP",
            },
            status: "pending",
            expires_at: "2026-12-29T10:07:00Z",
          },
          intent: "book_proposal",
        }),
      });
      return;
    }

    await route.fulfill({ status: 404, contentType: "application/json", body: "{}" });
  });

  await page.goto(`/me/chat?lang=ar-EG&clinic=${CLINIC_A}&clinic_b=${CLINIC_B}`);
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.getByText("مساعدة إدارية فقط — ليست استشارة طبية")).toBeVisible();
  await expect(page.getByText("الحجز اليدوي المباشر")).toBeVisible();

  await page.getByLabel("رسالتك لاستقبال العيادة").fill("عن سعر الكشف بكرة في فرع الزمالك");
  await page.getByRole("button", { name: "إرسال" }).click();

  await expect(page.getByText("سياسة الكشف والأسعار - فرع الزمالك (v2)")).toBeVisible();
  await expect(page.getByText("مراجعة المقترح قبل التنفيذ")).toBeVisible();
  await expect(page.getByText("2026-12-30 15:00 Africa/Cairo", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "تأكيد وتنفيذ عبر نظام الحجز" })).toBeVisible();

  await assertWcagAA(page);
  await page.screenshot({ path: path.join(SHOTS_DIR, "p09-ar-rtl-320.png"), fullPage: true });

  // Verify 200% text scaling does not trigger horizontal overflow at 320px
  await page.addStyleTag({ content: "html { font-size: 200% !important; }" });
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(4);
});

test("US3 en-EG LTR 1280px: P09 clinic-switch isolation, durable handoff ref, P10 own-history delete & forced-colors", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 900 });

  let conversationsList = [
    {
      id: "conv-b1",
      version: 2,
      clinic_id: CLINIC_B,
      clinic_labels: { ar: "عيادة المعادي التخصصية", en: "Maadi Specialty Clinic" },
      locale: "en-EG",
      title: "Maadi Specialty Clinic",
      status: "handed_off",
      last_active_at: "2026-12-29T10:15:00Z",
      message_count: 2,
      has_pending_action: false,
    },
  ];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const p = url.pathname;

    if (p === "/api/v1/directory/clinics") {
      await route.fulfill({ json: clinicPage });
      return;
    }

    if (p === `/api/v1/clinics/${CLINIC_A}/conversations` && req.method() === "POST") {
      await route.fulfill({
        status: 201,
        contentType: "application/json",
        body: JSON.stringify({
          conversation: {
            id: "conv-a2",
            version: 1,
            clinic_id: CLINIC_A,
            clinic_labels: { ar: "عيادة النيل التخصصية", en: "Nile Specialty Clinic" },
            locale: "en-EG",
            title: "Nile Specialty Clinic",
            status: "active",
            last_active_at: "2026-12-29T10:00:00Z",
          },
          invalidated_prior_proposals: 0,
          branches: [],
          fallback_contact: { clinic_id: CLINIC_A, phone: "+20227350014", handoff_target: "desk", support_hours: "09:00-21:00" },
          receptionist_enabled: true,
          proposals_enabled: true,
          messages: [{ id: "m-old", sequence: 1, role: "assistant", body: "PRIOR-CLINIC-A-ONLY-CONTEXT" }],
          pending_action: null,
        }),
      });
      return;
    }

    if (p === `/api/v1/clinics/${CLINIC_B}/conversations` && req.method() === "POST") {
      await route.fulfill({
        status: 201,
        contentType: "application/json",
        body: JSON.stringify({
          conversation: {
            id: "conv-b1",
            version: 1,
            clinic_id: CLINIC_B,
            clinic_labels: { ar: "عيادة المعادي التخصصية", en: "Maadi Specialty Clinic" },
            locale: "en-EG",
            title: "Maadi Specialty Clinic",
            status: "active",
            last_active_at: "2026-12-29T10:10:00Z",
          },
          invalidated_prior_proposals: 1,
          branches: [],
          fallback_contact: { clinic_id: CLINIC_B, phone: "+20225190014", handoff_target: "maadi_desk", support_hours: "09:00-21:00" },
          receptionist_enabled: true,
          proposals_enabled: true,
          messages: [],
          pending_action: null,
        }),
      });
      return;
    }

    if (p === `/api/v1/clinics/${CLINIC_B}/conversations/conv-b1/handoff` && req.method() === "POST") {
      await route.fulfill({
        status: 201,
        contentType: "application/json",
        body: JSON.stringify({
          case_reference: "HD-9876543210",
          conversation_version: 2,
          message: "Your request has been routed to clinic reception staff. Case number: HD-9876543210. Status: pending human review (no staff reply yet).",
          fallback_contact: { clinic_id: CLINIC_B, phone: "+20225190014", handoff_target: "maadi_desk", support_hours: "09:00-21:00" },
        }),
      });
      return;
    }

    if (p === "/api/v1/me/conversations" && req.method() === "GET") {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ items: conversationsList }),
      });
      return;
    }

    if (p === `/api/v1/clinics/${CLINIC_B}/conversations/conv-b1` && req.method() === "DELETE") {
      conversationsList = [];
      await route.fulfill({ status: 204 });
      return;
    }

    await route.fulfill({ status: 404, contentType: "application/json", body: "{}" });
  });

  await page.goto(`/me/chat?lang=en-EG&clinic=${CLINIC_A}&clinic_b=${CLINIC_B}`);
  await expect(page.getByText("PRIOR-CLINIC-A-ONLY-CONTEXT")).toBeVisible();

  // Switch clinic to Clinic B -> prior context MUST disappear & isolation banner MUST show!
  await page.getByLabel("Select clinic").selectOption(CLINIC_B);
  await expect(page.getByText("PRIOR-CLINIC-A-ONLY-CONTEXT")).toHaveCount(0);
  await expect(page.getByText("Clinic changed — started a fresh isolated thread.")).toBeVisible();

  // Request clinic staff -> durable case ref HD-9876543210 shown!
  await page.getByRole("button", { name: "Request clinic staff" }).click();
  await expect(page.getByText("HD-9876543210").first()).toBeVisible();

  await assertWcagAA(page);
  await page.screenshot({ path: path.join(SHOTS_DIR, "p09-en-ltr-1280-switch-handoff.png"), fullPage: true });

  // Navigate to P10 conversation history & confirm own-history deletion
  await page.getByRole("link", { name: "My conversations" }).click();
  await expect(page.getByRole("heading", { name: "Conversation history" })).toBeVisible();
  await assertWcagAA(page);

  await page.getByRole("button", { name: "Delete history" }).click();
  await page.getByRole("button", { name: "Confirm permanent delete" }).click();
  await expect(page.getByText("No saved conversations yet.")).toBeVisible();

  await page.emulateMedia({ forcedColors: "active" });
  await assertWcagAA(page);
});

test("C07 & C08 ar-EG RTL 768px: Receptionist settings, knowledge approval & immediate withdrawal", async ({ page }) => {
  await page.setViewportSize({ width: 768, height: 900 });

  let docs = [
    {
      id: "doc-1",
      version: 1,
      clinic_id: CLINIC_A,
      knowledge_base_id: "kb-1",
      locale: "ar-EG",
      revision: 1,
      source_key: "zamalek-hours",
      title: "ساعات العمل - فرع الزمالك",
      content: "فرع الزمالك يعمل يومياً من 9 صباحاً إلى 9 مساءً بتوقيت القاهرة.",
      checksum: "a".repeat(64),
      drafted_by: "user-rec",
      approved_by: null,
      status: "draft",
      branch_id: BRANCH_A2,
      branch_labels: { ar: "فرع الزمالك", en: "Zamalek Branch" },
      audience: "patient",
      scan_findings: [],
      chunk_count: 0,
      is_active_revision: false,
      updated_at: "2026-12-29T09:00:00Z",
    },
  ];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const p = url.pathname;

    if (p === `/api/v1/clinics/${CLINIC_A}/receptionist` && req.method() === "GET") {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          clinic_id: CLINIC_A,
          clinic_labels: { ar: "عيادة النيل التخصصية", en: "Nile Specialty Clinic" },
          active: {
            id: "cfg-1",
            version: 1,
            clinic_id: CLINIC_A,
            branch_id: null,
            revision: 2,
            languages: ["ar-EG", "en-EG"],
            policy: {
              support_hours: "09:00-21:00 Africa/Cairo",
              fallback_phone: "+20227350014",
              tone: "warm_formal",
              proposals_enabled: true,
              spend_ceiling_micros: 500000,
            },
            knowledge_base_id: "kb-1",
            model_key: "deterministic-only",
            handoff_target: "clinic_reception_desk",
            enabled: true,
            updated_at: "2026-12-29T08:00:00Z",
          },
          revisions: [],
          branches: [],
          today_cost_micros: 1200,
          manual_booking_always_available: true,
        }),
      });
      return;
    }

    if (p === `/api/v1/clinics/${CLINIC_A}/knowledge` && req.method() === "GET") {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          clinic_id: CLINIC_A,
          can_publish: true,
          actor_id: "user-mgr",
          knowledge_bases: [],
          documents: docs,
        }),
      });
      return;
    }

    if (p === `/api/v1/clinics/${CLINIC_A}/knowledge/doc-1/publish` && req.method() === "POST") {
      docs = [{ ...docs[0], version: 2, status: "published", chunk_count: 1, approved_by: "user-mgr", is_active_revision: true }];
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ document: docs[0] }),
      });
      return;
    }

    if (p === `/api/v1/clinics/${CLINIC_A}/knowledge/doc-1/withdraw` && req.method() === "POST") {
      docs = [{ ...docs[0], version: 3, status: "withdrawn", chunk_count: 0, is_active_revision: false }];
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ document: docs[0], purged_chunks: 1 }),
      });
      return;
    }

    await route.fulfill({ status: 404, contentType: "application/json", body: "{}" });
  });

  await page.goto(`/work/assistant?lang=ar-EG&clinic=${CLINIC_A}`);
  await expect(page.getByRole("heading", { name: "إعدادات مساعد الاستقبال (C07)" })).toBeVisible();
  await expect(page.getByText("تعطيل المساعد أو انتهاء الحد اليومي يُبقي الحجز اليدوي المباشر والدعم البشري متاحين بالكامل.")).toBeVisible();
  await assertWcagAA(page);
  await page.screenshot({ path: path.join(SHOTS_DIR, "c07-ar-rtl-768-settings.png"), fullPage: true });

  await page.getByRole("button", { name: "فتح قاعدة المعرفة (C08)" }).click();
  await expect(page.getByRole("heading", { name: "إدارة معرفة العيادة (C08)" })).toBeVisible();

  // Independent manager approves & publishes -> then withdraws & purges chunks!
  await page.getByRole("button", { name: "اعتماد ونشر مستقل" }).click();
  await expect(page.getByRole("article").getByText("منشور ومفعّل")).toBeVisible();
  await page.screenshot({ path: path.join(SHOTS_DIR, "c08-ar-rtl-768-knowledge.png"), fullPage: true });

  await page.getByRole("button", { name: "سحب فوري وإزالة المقاطع" }).click();
  await expect(page.getByRole("article").getByText("مسحوب")).toBeVisible();
  await assertWcagAA(page);
});
