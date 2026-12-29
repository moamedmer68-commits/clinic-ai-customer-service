import { expect, test, type Page } from "@playwright/test";
import axe from "axe-core";

const clinic = "00000000-0000-4000-8000-000000000001";
const branch = "00000000-0000-4000-8000-000000000002";
const hold = "00000000-0000-4000-8000-000000000003";
const checkoutId = "00000000-0000-4000-8000-000000000004";
const refundId = "00000000-0000-4000-8000-000000000005";
const scope = `/clinics/${clinic}/branches/${branch}`;
const paymentPath = `/me/payments/${checkoutId}`;
const expires = "2027-01-01T10:15:00Z";

async function checkAxe(page: Page) {
  await page.addScriptTag({ content: axe.source });
  const findings = await page.evaluate(async () => (await (window as any).axe.run({
    runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"] },
  })).violations.map((violation: { id: string }) => violation.id));
  expect(findings).toEqual([]);
}

function checkout(state: "pending" | "review" | "confirmed", captured = false) {
  return {
    id: checkoutId, hold_id: hold, state, capture_verified: captured,
    amount_minor: 10000, remaining_minor: 10000, expires_at: expires, currency: "EGP",
    visit_reference: state === "confirmed" ? "APT-DEMO-016" : null,
    receipt_no: state === "confirmed" ? "RCP-DEMO-016" : null,
    refunded_minor: 0, pending_refund_minor: 0,
  };
}

test("English hosted checkout and Arabic return require verified capture and booking evidence", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 320, height: 780 });
  let opened = false;
  let captured = false;
  let confirmed = false;
  let writes = 0;
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname.replace("/api/v1", "");
    if (path === `/me/payment-quotes/${hold}`) {
      await route.fulfill({ json: {
        hold_id: hold, clinic_id: clinic, branch_id: branch, version: 1,
        amount_minor: 10000, remaining_minor: 10000, currency: "EGP", expires_at: expires,
        policy_version: 1, checkout: opened ? checkout(confirmed ? "confirmed" : "pending", captured) : null,
      } });
    } else if (path === `${scope}/checkout`) {
      expect(request.headers()["if-match"]).toBe('"1"');
      expect(request.headers()["idempotency-key"]).toBeTruthy();
      expect(request.postDataJSON()).toEqual({ hold_id: hold, expected_amount_minor: 10000, agreed_to_terms: true });
      opened = true;
      writes++;
      await route.fulfill({ status: 201, json: checkout("pending") });
    } else if (path === `${paymentPath}/simulate`) {
      expect(request.postDataJSON()).toEqual({ outcome: "captured" });
      captured = true;
      writes++;
      await route.fulfill({ json: checkout("pending", true) });
    } else if (path === `${paymentPath}/confirm`) {
      expect(captured).toBe(true);
      confirmed = true;
      writes++;
      await route.fulfill({ json: checkout("confirmed", true) });
    } else if (path === paymentPath) {
      await route.fulfill({ json: checkout("pending", captured) });
    } else {
      await route.fulfill({ status: 404, json: { error: { code: "not_found" } } });
    }
  });

  await page.goto(`/visits/${hold}/pay?lang=en-EG`);
  await expect(page.getByRole("heading", { name: "Pay an appointment deposit" })).toBeVisible();
  await expect(page.getByText("Remaining at the clinic")).toBeVisible();
  await page.getByRole("checkbox", { name: "I accept the deposit, cancellation and refund terms." }).focus();
  await page.keyboard.press("Space");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: "Continue to sandbox checkout" })).toBeFocused();
  await page.screenshot({ path: testInfo.outputPath("01-quote-en-320.png"), fullPage: true });
  await checkAxe(page);
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Sandbox checkout" })).toBeVisible();
  await expect(page.getByText("Pending verification", { exact: true })).toBeVisible();
  await expect(page.getByRole("textbox")).toHaveCount(0);
  await page.getByRole("button", { name: "Simulate successful payment" }).click();
  await expect(page.getByRole("heading", { name: "Pay an appointment deposit" })).toBeVisible();
  await expect(page.getByText("Pending verification", { exact: true })).toBeVisible();
  await expect(page.getByText("RCP-DEMO-016")).toHaveCount(0);
  await page.getByRole("button", { name: "العربية" }).click();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.getByText("في انتظار التحقق", { exact: true })).toBeVisible();
  expect(writes).toBe(2);
  await page.screenshot({ path: testInfo.outputPath("02-pending-ar-320.png"), fullPage: true });
  await page.getByRole("button", { name: "أكّد الزيارة" }).click();
  await expect(page.getByText("الزيارة اتأكدت", { exact: true })).toBeVisible();
  await expect(page.getByText("RCP-DEMO-016")).toBeVisible();
  await checkAxe(page);
  expect(writes).toBe(3);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  await page.screenshot({ path: testInfo.outputPath("03-receipt-ar-320.png"), fullPage: true });
  // Verify 200% text zoom and forced-colors mode stay legible without horizontal clipping.
  await page.evaluate(() => { document.documentElement.style.fontSize = "200%"; });
  await expect(page.getByText("RCP-DEMO-016")).toBeVisible();
  await page.emulateMedia({ forcedColors: "active" });
  await checkAxe(page);
  await page.emulateMedia({ forcedColors: "none" });
  await page.evaluate(() => { document.documentElement.style.fontSize = ""; });
});

test("branch settlement retains masked exception and routes a partial refund for approval", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  let refund = false;
  let settled = false;
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname.replace("/api/v1", "");
    if (path === `${scope}/settlements`) {
      await route.fulfill({ json: {
        local_day: "2026-12-29", currency: "EGP", captured_minor: 20000, credited_minor: 10000,
        provider_minor: 20000, refunded_minor: settled ? 2000 : 0, cash_minor: 7000,
        cash_expenses_minor: 1500, unexplained_minor: 0,
        exceptions: [{ id: "late", reason: "hold_expired", amount_minor: 10000, refundable_minor: 10000 }],
        payments: [{
          ...checkout("confirmed", true),
          refunded_minor: settled ? 2000 : 0,
          pending_refund_minor: refund && !settled ? 2000 : 0,
          refundable_minor: settled || refund ? 8000 : 10000,
        }],
        can_approve: true,
        refunds: refund && !settled ? [{
          id: refundId, checkout_id: checkoutId, version: 1, currency: "EGP", amount_minor: 2000,
          state: "requested", original_receipt_no: "RCP-DEMO-016",
        }] : [],
      } });
    } else if (path === `${scope}/refunds`) {
      expect(request.postDataJSON()).toEqual({ checkout_id: checkoutId, amount_minor: 2000, reason_code: "cancellation" });
      refund = true;
      await route.fulfill({ status: 201, json: { id: refundId, state: "requested" } });
    } else if (path === `${scope}/refunds/${refundId}/approve`) {
      expect(request.headers()["if-match"]).toBe('"1"');
      settled = true;
      await route.fulfill({ json: { id: refundId, state: "settled", adjustment_no: "ADJ-DEMO-016" } });
    } else {
      await route.fulfill({ status: 404, json: { error: { code: "not_found" } } });
    }
  });
  await page.goto(`/work/settlements?clinic=${clinic}&branch=${branch}&lang=en-EG`);
  await expect(page.getByRole("heading", { name: "Online settlement" })).toBeVisible();
  await expect(page.getByText("Verified captures")).toBeVisible();
  await expect(page.getByText("Posted cash expenses")).toBeVisible();
  await expect(page.getByText("Hold expired")).toBeVisible();
  await expect(page.getByRole("link", { name: "Cash drawer and expenses" })).toBeVisible();
  await page.getByRole("button", { name: "Request refund" }).last().click();
  await page.getByLabel("Refund amount in EGP").fill("20");
  await page.getByLabel("Refund reason").selectOption("cancellation");
  await page.getByRole("button", { name: "Request refund" }).last().click();
  await expect(page.getByRole("button", { name: "Approve refund" })).toBeVisible();
  await checkAxe(page);
  await page.screenshot({ path: testInfo.outputPath("04-settlement-en-1280.png"), fullPage: true });
  await page.getByRole("button", { name: "Approve refund" }).click();
  await expect(page.getByText("Refund settled.", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Approve refund" })).toHaveCount(0);
});

test("Arabic RTL 768px settlement displays mismatch pause alert and clean separation", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 768, height: 1024 });
  await page.route("**/api/v1/**", async (route) => {
    const path = new URL(route.request().url()).pathname.replace("/api/v1", "");
    if (path === `${scope}/settlements`) {
      await route.fulfill({ json: {
        local_day: "2026-12-29", currency: "EGP", captured_minor: 10000, credited_minor: 10000,
        provider_minor: 10050, refunded_minor: 3000, cash_minor: 7000, cash_expenses_minor: 1500,
        unexplained_minor: 50,
        exceptions: [{ id: "mismatch-1", reason: "amount_mismatch", amount_minor: 10050, refundable_minor: 0 }],
        payments: [{ ...checkout("confirmed", true), refunded_minor: 3000, pending_refund_minor: 2000, refundable_minor: 5000 }],
        can_approve: true,
        refunds: [{
          id: refundId, checkout_id: checkoutId, version: 1, currency: "EGP", amount_minor: 2000,
          state: "requested", original_receipt_no: "RCP-DEMO-016",
        }],
      } });
    } else if (path === "/admin/payments") {
      await route.fulfill({ json: { masked: true, exceptions: [{ reason: "amount_mismatch", count: 1 }] } });
    } else {
      await route.fulfill({ status: 404, json: { error: { code: "not_found" } } });
    }
  });
  await page.goto(`/work/settlements?clinic=${clinic}&branch=${branch}&lang=ar-EG`);
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.getByRole("heading", { name: "تسوية الدفع الإلكتروني", exact: true })).toBeVisible();
  await expect(page.getByRole("alert")).toContainText("فرق بدون تفسير");
  await expect(page.getByText("مصروفات الكاش المسجلة")).toBeVisible();
  await expect(page.getByText("الرصيد القابل للاسترداد")).toHaveCount(2);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(768);
  await checkAxe(page);
  await page.screenshot({ path: testInfo.outputPath("05-settlement-ar-768.png"), fullPage: true });

  await page.goto("/admin/payments?lang=ar-EG");
  await expect(page.getByRole("heading", { name: "حالات الدفع اللي محتاجة مراجعة" })).toBeVisible();
  await expect(page.getByText("مبلغ مختلف")).toBeVisible();
  await checkAxe(page);
});
