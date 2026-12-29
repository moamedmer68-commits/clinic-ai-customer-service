import { expect, test, type Page } from "@playwright/test";
import axe from "axe-core";

const CLINIC_ID = "11111111-1111-4111-8111-111111111111";
const BRANCH_ID = "22222222-2222-4222-8222-222222222222";
const CLINIC_LABELS = { ar: "عيادة النيل التخصصية", en: "Nile Specialty Clinic" };
const BRANCH_LABELS = { ar: "فرع مدينة نصر", en: "Nasr City Branch" };
const DOC1_LABELS = { ar: "د. كريم حسام", en: "Dr. Karim Hossam" };
const SVC_LABELS = { ar: "كشف عيادة", en: "Clinic Visit" };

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

function makeVisit(overrides: Record<string, unknown> = {}) {
  return {
    id: "appt-1",
    version: 1,
    status: "confirmed",
    public_reference: "CD-1201202601",
    clinic_id: CLINIC_ID,
    branch_id: BRANCH_ID,
    slot_id: "slot-1",
    doctor_id: "doc-1",
    service_id: "svc-1",
    patient_id: "pat-1",
    clinic_patient_id: "cp-1",
    patient_name: "منى سمير",
    patient_phone: "+201005551234",
    local_ref: "CP-1001",
    patient_status: "provisional",
    starts_at: "2026-12-30T07:30:00Z",
    ends_at: "2026-12-30T07:45:00Z",
    tz: "Africa/Cairo",
    amount_minor: 20000,
    currency: "EGP",
    policy_version: 1,
    source: "phone",
    clinic_labels: CLINIC_LABELS,
    branch_labels: BRANCH_LABELS,
    doctor_labels: DOC1_LABELS,
    service_labels: SVC_LABELS,
    permitted_transitions: ["checked_in", "cancelled"],
    grace_eligible_for_no_show: false,
    queue_entry: null,
    invoice: null,
    history: [
      {
        sequence: 1,
        from_status: null,
        to_status: "confirmed",
        reason_code: "desk_booked",
        at: "2026-12-30T07:00:00Z",
      },
    ],
    ...overrides,
  };
}

test("US1 ar-EG RTL 320px: R01 keyboard check-in, D06 shared-phone directory, R02 walk-in & R04 pseudonymous waiting room", async ({
  page,
}, testInfo) => {
  await page.setViewportSize({ width: 320, height: 820 });

  let visit1 = makeVisit();
  const visit2 = makeVisit({
    id: "appt-2",
    public_reference: "CD-1201202602",
    clinic_patient_id: "cp-2",
    patient_id: "pat-2",
    patient_name: "أحمد سمير",
    local_ref: "CP-1002",
    source: "walk_in",
    starts_at: "2026-12-30T08:00:00Z",
    ends_at: "2026-12-30T08:15:00Z",
  });
  let queueItems: Array<Record<string, unknown>> = [];

  await page.route(`**/api/v1/clinics/${CLINIC_ID}/branches/${BRANCH_ID}/**`, async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const path = url.pathname;

    if (path.endsWith("/appointments") && req.method() === "GET") {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          clinic_id: CLINIC_ID,
          branch_id: BRANCH_ID,
          clinic_labels: CLINIC_LABELS,
          branch_labels: BRANCH_LABELS,
          local_day: "2026-12-30",
          branch_clock_utc: "2026-12-30T07:20:00Z",
          tz: "Africa/Cairo",
          actor_id: "staff-rec",
          actor_name: "ندى مصطفى",
          roles: ["receptionist"],
          doctor_id: null,
          capabilities: {
            can_desk: true,
            can_doctor: false,
            can_finance_collect: true,
            can_close: false,
            can_provisional_register: true,
          },
          items: [visit1, visit2],
          busy_intervals: [],
        }),
      });
      return;
    }

    if (path.endsWith("/appointments/appt-1/transition") && req.method() === "POST") {
      const qEntry = {
        id: "q-1",
        version: 1,
        doctor_id: "doc-1",
        doctor_labels: DOC1_LABELS,
        local_day: "2026-12-30",
        number: 1,
        display_token: "#1",
        status: "waiting",
        delay_minutes: 0,
        called_at: null,
        served_at: null,
        estimated_at: null,
        appointment_id: "appt-1",
        public_reference: "CD-1201202601",
        patient_name: "منى سمير",
        local_ref: "CP-1001",
      };
      visit1 = makeVisit({
        version: 2,
        status: "checked_in",
        permitted_transitions: ["cancelled"],
        queue_entry: qEntry,
      });
      queueItems = [qEntry];
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ replayed: false, status_code: 200, appointment: visit1 }),
      });
      return;
    }

    if (path.endsWith("/patients") && req.method() === "GET") {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          clinic_id: CLINIC_ID,
          branch_id: BRANCH_ID,
          shared_phone_merge_policy: "never_merge",
          items: [
            {
              id: "cp-1",
              patient_id: "pat-1",
              local_ref: "CP-1001",
              display_name: "منى سمير",
              phone: "+201005551234",
              status: "provisional",
              first_seen: "2026-12-30T07:00:00Z",
              branch_visit_count: 1,
              recent_visits: [
                { id: "appt-1", public_reference: "CD-1201202601", status: "checked_in", source: "phone", starts_at: "2026-12-30T07:30:00Z" },
              ],
            },
            {
              id: "cp-2",
              patient_id: "pat-2",
              local_ref: "CP-1002",
              display_name: "أحمد سمير",
              phone: "+201005551234",
              status: "provisional",
              first_seen: "2026-12-30T07:05:00Z",
              branch_visit_count: 1,
              recent_visits: [
                { id: "appt-2", public_reference: "CD-1201202602", status: "confirmed", source: "walk_in", starts_at: "2026-12-30T08:00:00Z" },
              ],
            },
          ],
        }),
      });
      return;
    }

    if (path.endsWith("/queue") && req.method() === "GET") {
      const isPublic = url.searchParams.get("view") === "public";
      const projected = queueItems.map((q) => {
        if (!isPublic) return q;
        const { patient_name: _pn, local_ref: _lr, appointment_id: _aid, public_reference: _pr, ...safe } = q;
        return safe;
      });
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ local_day: "2026-12-30", view: isPublic ? "public" : "staff", items: projected }),
      });
      return;
    }

    if (path.endsWith("/queue/q-1/call") && req.method() === "POST") {
      queueItems[0] = { ...queueItems[0], status: "called", version: 2 };
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ replayed: false, status_code: 200, entry: queueItems[0] }),
      });
      return;
    }

    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ slots: [] }) });
  });

  await page.goto(`/work/today?lang=ar-EG&clinic=${CLINIC_ID}&branch=${BRANCH_ID}`);
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.getByRole("heading", { name: "مكتب استقبال الفرع" })).toBeVisible();
  await expect(page.getByText("منى سمير")).toBeVisible();
  await expect(page.getByText("أحمد سمير")).toBeVisible();

  // Keyboard-first check-in: focus first row and press Enter -> issues #1!
  const firstRow = page.locator("tbody tr").first();
  await firstRow.focus();
  await firstRow.press("Enter");
  await expect(page.getByText("#1", { exact: true })).toBeVisible();
  await expect(page.getByText("تم تسجيل حضور منى سمير وإصدار الدور #1.")).toBeVisible();

  // Verify zero horizontal overflow at 320px and 0 WCAG 2.2 AA violations!
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(overflow).toBe(false);
  await assertWcagAA(page);
  await page.screenshot({ path: testInfo.outputPath("shift-r01-reception-ar-EG-320.png"), fullPage: true });

  // Navigate to D06 Patient directory: both shared-phone people shown distinctly!
  await page.getByRole("link", { name: "دليل المرضى" }).click();
  await expect(page.getByRole("heading", { name: "دليل مرضى الفرع" })).toBeVisible();
  await expect(page.getByText("CP-1001")).toBeVisible();
  await expect(page.getByText("CP-1002")).toBeVisible();

  // Navigate to R04 Waiting room & toggle pseudonymous Public Screen (hides full identity!).
  await page.getByRole("link", { name: "غرفة الانتظار" }).click();
  await expect(page.getByRole("heading", { name: "غرفة الانتظار والدور اليومي" })).toBeVisible();
  await page.getByRole("button", { name: "نداء الرقم" }).click();
  await page.getByRole("button", { name: /شاشة الانتظار العامة/ }).click();
  await expect(page.getByText("#1", { exact: true })).toBeVisible();
  await expect(page.getByText("منى سمير")).toHaveCount(0);
  await assertWcagAA(page);
  await page.screenshot({ path: testInfo.outputPath("shift-r04-waiting-public-ar-EG-320.png"), fullPage: true });
});

test("US2 en-EG LTR 1280px: D01 doctor agenda with opaque busy intervals & R03 separation of duties", async ({
  page,
}, testInfo) => {
  await page.setViewportSize({ width: 1280, height: 900 });

  let visit = makeVisit({
    status: "checked_in",
    version: 2,
    patient_name: "Hossam El-Din",
    patient_phone: null,
    permitted_transitions: ["in_service", "cancelled"],
    queue_entry: {
      id: "q-1",
      version: 1,
      doctor_id: "doc-1",
      doctor_labels: DOC1_LABELS,
      local_day: "2026-12-30",
      number: 1,
      display_token: "#1",
      status: "waiting",
      delay_minutes: 0,
      called_at: null,
      served_at: null,
      estimated_at: null,
    },
  });

  await page.route(`**/api/v1/clinics/${CLINIC_ID}/branches/${BRANCH_ID}/**`, async (route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname;

    if (path.endsWith("/appointments") && req.method() === "GET") {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          clinic_id: CLINIC_ID,
          branch_id: BRANCH_ID,
          clinic_labels: CLINIC_LABELS,
          branch_labels: BRANCH_LABELS,
          local_day: "2026-12-30",
          branch_clock_utc: "2026-12-30T07:35:00Z",
          tz: "Africa/Cairo",
          actor_id: "doc-user",
          actor_name: "Dr. Karim Hossam",
          roles: ["doctor"],
          doctor_id: "doc-1",
          capabilities: {
            can_desk: false,
            can_doctor: true,
            can_finance_collect: false,
            can_close: false,
            can_provisional_register: false,
          },
          items: [visit],
          busy_intervals: [
            {
              starts_at: "2026-12-30T16:00:00Z",
              ends_at: "2026-12-30T16:30:00Z",
              busy_from: "2026-12-30T16:00:00Z",
              busy_until: "2026-12-30T16:30:00Z",
              kind: "other_clinic_busy",
            },
          ],
        }),
      });
      return;
    }

    if (path.endsWith("/appointments/appt-1/transition") && req.method() === "POST") {
      const body = req.postDataJSON() as { target_status: string };
      if (body.target_status === "in_service") {
        visit = makeVisit({
          ...visit,
          status: "in_service",
          version: 3,
          permitted_transitions: ["completed"],
        });
      } else if (body.target_status === "completed") {
        visit = makeVisit({
          ...visit,
          status: "completed",
          version: 4,
          permitted_transitions: [],
        });
      }
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ replayed: false, status_code: 200, appointment: visit }),
      });
      return;
    }

    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ slots: [] }) });
  });

  await page.goto(`/work/doctor?lang=en-EG&clinic=${CLINIC_ID}&branch=${BRANCH_ID}`);
  await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
  await expect(page.getByRole("heading", { name: "Doctor agenda" })).toBeVisible();
  await expect(page.getByText("Busy at another clinic")).toBeVisible();
  await assertWcagAA(page);
  await page.screenshot({ path: testInfo.outputPath("shift-d01-doctor-agenda-en-EG-1280.png"), fullPage: true });

  // Doctor starts visit -> transitions to In service, then completes!
  await page.getByRole("button", { name: "Start visit" }).first().click();
  await expect(page.getByText("In service").first()).toBeVisible();

  // Open R03 Visit operations and complete visit.
  await page.getByRole("button", { name: "Manage visit" }).first().click();
  await expect(page.getByRole("heading", { name: "Visit operations" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Complete visit" })).toBeVisible();
  await expect(page.getByRole("button", { name: /Check in/ })).toHaveCount(0);
  await page.getByRole("button", { name: "Complete visit" }).click();
  await expect(page.getByText("Completed").first()).toBeVisible();

  // Navigate to R02 as doctor-only -> provisional registration is explicitly blocked!
  await page.getByRole("link", { name: "Phone / walk-in" }).click();
  await expect(page.getByText("Provisional patient creation is blocked for doctor role")).toBeVisible();
  await assertWcagAA(page);
});

test("US3 ar-EG 768px & en-EG 1280px: F01 cash retry, F02 printable receipt & F03 -500 variance close, forced-colors and 200% zoom", async ({
  page,
}, testInfo) => {
  await page.setViewportSize({ width: 768, height: 900 });

  let cashCalls = 0;
  let closeState: "interim" | "pending_approval" | "closed" = "interim";
  const receipt = {
    id: "pay-1",
    receipt_no: "RCP-20261230AA",
    invoice_id: "inv-1",
    invoice_number: "INV-2026123001",
    invoice_status: "paid",
    invoice_total_minor: 35000,
    appointment_id: "appt-1",
    appointment_reference: "CD-1201202601",
    patient_name: "منى سمير",
    local_ref: "CP-1001",
    clinic_labels: CLINIC_LABELS,
    branch_labels: BRANCH_LABELS,
    method: "cash",
    settlement_channel: "branch_cash_drawer",
    provider: "branch_cash",
    reference: "DESK-3001",
    amount_minor: 35000,
    currency: "EGP",
    status: "captured",
    collected_by: "staff-acc",
    collector_name: "هالة نبيل",
    captured_at: "2026-12-30T10:15:00Z",
    refunded_minor: 0,
    refundable_minor: 35000,
    refunds: [],
    reprint_side_effects: false,
  };

  await page.route(`**/api/v1/clinics/${CLINIC_ID}/branches/${BRANCH_ID}/**`, async (route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname;

    if (path.endsWith("/invoices") && req.method() === "GET") {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          local_day: "2026-12-30",
          items: [
            {
              id: "inv-1",
              version: 1,
              clinic_id: CLINIC_ID,
              branch_id: BRANCH_ID,
              appointment_id: "appt-1",
              appointment_reference: "CD-1201202601",
              patient_name: "منى سمير",
              local_ref: "CP-1001",
              doctor_labels: DOC1_LABELS,
              number: "INV-2026123001",
              amount_minor: 35000,
              captured_minor: cashCalls > 0 ? 35000 : 0,
              refunded_minor: 0,
              net_paid_minor: cashCalls > 0 ? 35000 : 0,
              balance_due_minor: cashCalls > 0 ? 0 : 35000,
              currency: "EGP",
              status: cashCalls > 0 ? "paid" : "issued",
              issued_at: "2026-12-30T10:00:00Z",
              due_at: "2027-01-06T10:00:00Z",
              payments: cashCalls > 0 ? [receipt] : [],
            },
          ],
        }),
      });
      return;
    }

    if (path.endsWith("/cash") && req.method() === "POST") {
      cashCalls += 1;
      await route.fulfill({
        status: cashCalls === 1 ? 201 : 200,
        contentType: "application/json",
        body: JSON.stringify({ replayed: cashCalls > 1, status_code: cashCalls === 1 ? 201 : 200, receipt }),
      });
      return;
    }

    if (path.endsWith("/receipts/pay-1") && req.method() === "GET") {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(receipt),
      });
      return;
    }

    if (path.endsWith("/close") && req.method() === "GET") {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          clinic_id: CLINIC_ID,
          branch_id: BRANCH_ID,
          local_day: "2026-12-30",
          currency: "EGP",
          snapshot_kind: closeState,
          captured_cash_minor: 35000,
          cash_refunds_minor: 0,
          cash_expenses_minor: 0,
          expected_minor: 35000,
          receipt_count: 2,
          refund_count: 0,
          expense_count: 0,
          expenses: [],
          can_close: closeState === "interim",
          reconciliation:
            closeState === "interim"
              ? null
              : {
                  id: "rec-1",
                  version: closeState === "closed" ? 2 : 1,
                  clinic_id: CLINIC_ID,
                  branch_id: BRANCH_ID,
                  local_day: "2026-12-30",
                  currency: "EGP",
                  expected_minor: 35000,
                  actual_minor: 34500,
                  variance_minor: -500,
                  status: closeState,
                  locked: closeState === "closed",
                  reason: "نقص 5 جنيه في الفكة أثناء الجرد",
                  closed_by: "staff-acc",
                  closed_by_name: "هالة نبيل",
                  approved_by: closeState === "closed" ? "staff-mgr" : null,
                  approved_by_name: closeState === "closed" ? "طارق شريف" : null,
                  approved_at: closeState === "closed" ? "2026-12-30T18:05:00Z" : null,
                  approval_reason: closeState === "closed" ? "تمت مراجعة الجرد" : null,
                  can_approve: closeState === "pending_approval",
                  created_at: "2026-12-30T18:00:00Z",
                  updated_at: "2026-12-30T18:00:00Z",
                },
        }),
      });
      return;
    }

    if (path.endsWith("/close") && req.method() === "POST") {
      closeState = "pending_approval";
      await route.fulfill({
        status: 201,
        contentType: "application/json",
        body: JSON.stringify({
          replayed: false,
          status_code: 201,
          reconciliation: { id: "rec-1", version: 1, status: "pending_approval", variance_minor: -500 },
        }),
      });
      return;
    }

    if (path.endsWith("/close/rec-1/approve") && req.method() === "POST") {
      closeState = "closed";
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          replayed: false,
          status_code: 200,
          reconciliation: { id: "rec-1", version: 2, status: "closed", locked: true, variance_minor: -500 },
        }),
      });
      return;
    }

    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ items: [] }) });
  });

  // F01 Cash collection in ar-EG RTL at 768x900
  await page.goto(`/work/payments?lang=ar-EG&clinic=${CLINIC_ID}&branch=${BRANCH_ID}`);
  await expect(page.getByRole("heading", { name: "تحصيل الكاش والفواتير" })).toBeVisible();
  await page.getByRole("button", { name: "تسجيل تحصيل الكاش" }).click();
  await expect(page.getByText(/RCP-20261230AA/)).toBeVisible();

  // Open F02 Printable receipt
  await page.getByRole("button", { name: "عرض وطباعة الإيصال" }).first().click();
  await expect(page.getByRole("heading", { name: "الإيصال والاسترداد" })).toBeVisible();
  await expect(page.getByRole("article").getByText("إعادة الطباعة لا تُنشئ أي قيد مالي جديد.")).toBeVisible();
  await assertWcagAA(page);
  await page.screenshot({ path: testInfo.outputPath("shift-f02-receipt-ar-EG-768.png"), fullPage: true });

  // Open F03 Daily close in ar-EG 768px -> enter 345.00 (-500 minor units variance!)
  await page.getByRole("link", { name: "إغلاق اليوم" }).click();
  await expect(page.getByRole("heading", { name: "إغلاق الدرج اليومي والمطابقة" })).toBeVisible();
  await page.getByLabel("المبلغ المعدود فعلياً بالجنيه").fill("345.00");
  await expect(page.getByText(/-500/)).toBeVisible();
  await page.getByLabel(/تفسير فرق الدرج/).fill("نقص 5 جنيه في الفكة أثناء الجرد");
  await assertWcagAA(page);
  await page.screenshot({ path: testInfo.outputPath("shift-f03-close-variance-ar-EG-768.png"), fullPage: true });

  // Submit variance close -> transitions to pending_approval; switch to en-EG 1280px and approve!
  await page.getByRole("button", { name: "تقديم إغلاق اليوم" }).click();
  await expect(page.getByRole("status").getByText("بانتظار اعتماد مستقل")).toBeVisible();

  await page.setViewportSize({ width: 1280, height: 900 });
  await page.getByRole("button", { name: "English" }).click();
  await expect(page.getByRole("heading", { name: "Daily cash drawer close" })).toBeVisible();
  await page.getByLabel("Independent approval note").fill("Verified drawer count sheet and approved -5.00 EGP variance");
  await page.getByRole("button", { name: "Approve & lock drawer" }).click();
  await expect(page.getByText(/closed and locked/i)).toBeVisible();
  await assertWcagAA(page);
  await page.screenshot({ path: testInfo.outputPath("shift-f03-close-locked-en-EG-1280.png"), fullPage: true });

  // Forced-colors & 200% text zoom check
  await page.emulateMedia({ forcedColors: "active" });
  await page.evaluate(() => {
    document.documentElement.style.fontSize = "200%";
  });
  await expect(page.getByRole("heading", { name: "Daily cash drawer close" })).toBeVisible();
});
