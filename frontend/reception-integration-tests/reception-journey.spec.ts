import { expect, test, type BrowserContext } from "@playwright/test";
import { readFile, writeFile } from "node:fs/promises";
import path from "node:path";

type Session = { token: string; csrf: string };
const runDir = process.env.CAREDESK_RECEPTION_RUN_DIR ?? "test-results/reception-fixture";

async function signInFixture(context: BrowserContext, origin: string, session: Session) {
  await context.addCookies([{
    name: "caredesk_session", value: session.token, url: origin, httpOnly: true, sameSite: "Lax",
  }]);
  await context.addInitScript((csrf) => sessionStorage.setItem("caredesk_csrf", csrf), session.csrf);
}

test("published clinic, live doctor availability, booking receipt and staffed handoff", async ({ browser, page, baseURL }, testInfo) => {
  const session = JSON.parse(await readFile(path.join(runDir, "synthetic-session.json"), "utf8")) as {
    clinic: string; patient: Session; staff: Session;
  };
  const origin = baseURL!;

  await signInFixture(page.context(), origin, session.patient);
  await page.setViewportSize({ width: 768, height: 900 });
  await page.goto("/me/chat?lang=en-EG");
  await expect(page.getByRole("link", { name: "Direct manual booking" })).toHaveAttribute("href", "/search?lang=en-EG");
  await expect(page.getByRole("link", { name: "Open direct support" })).toHaveAttribute("href", "/me/help?lang=en-EG");
  const clinicPicker = page.getByLabel("Select clinic");
  await expect(clinicPicker.getByRole("option", { name: "Maadi Clinic" })).toBeAttached();
  await clinicPicker.selectOption({ label: "Maadi Clinic" });

  await page.getByLabel("Your message to clinic reception").fill("Show available slots for Dr. Sara tomorrow");
  await page.getByRole("button", { name: "Send", exact: true }).click();
  const option = page.locator(".gr-candidate-row").filter({ hasText: /Sara/i }).first();
  await expect(option).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath("01-doctor-availability-en.png"), fullPage: true });
  await option.getByRole("button", { name: "Select", exact: true }).click();

  await expect(page.getByRole("heading", { name: "Review proposal before confirmation" })).toBeVisible();
  await expect(page.getByText("400.00 EGP", { exact: true })).toBeVisible();
  const confirmed = page.waitForResponse((response) => response.url().endsWith("/decision") && response.request().method() === "POST");
  await page.getByRole("button", { name: "Confirm via booking authority" }).click();
  const decision = await confirmed;
  expect(decision.ok()).toBeTruthy();
  const { outcome, action } = await decision.json();
  expect(outcome).toBe("executed");
  expect(action.outcome_ref).toMatch(/^CD-/);
  await expect(page.getByRole("status").filter({ hasText: action.outcome_ref })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath("02-booking-receipt-en.png"), fullPage: true });

  const handoff = page.waitForResponse((response) => response.url().endsWith("/handoff") && response.request().method() === "POST");
  await page.getByRole("button", { name: "Request clinic staff" }).click();
  const saved = await handoff;
  expect(saved.status()).toBe(201);
  const { case_reference: reference } = await saved.json();
  await expect(page.getByText("Pending human clinic review — no staff reply yet.", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "العربية" }).click();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.getByText(reference, { exact: true })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath("03-persisted-handoff-ar.png"), fullPage: true });

  const staffContext = await browser.newContext({ baseURL: origin });
  try {
    await signInFixture(staffContext, origin, session.staff);
    const staff = await staffContext.newPage();
    await staff.goto(`/work/assistant/handoffs?lang=en-EG&clinic=${session.clinic}`);
    await expect(staff.getByText(reference, { exact: true })).toBeVisible();
    const ack = staff.waitForResponse((response) => response.url().endsWith("/acknowledge"));
    await staff.getByRole("button", { name: /acknowledge/i }).click();
    const acknowledged = await ack;
    expect(acknowledged.ok()).toBeTruthy();
    expect((await acknowledged.json()).ticket.status).toBe("acknowledged");
    await expect(staff.getByRole("status").filter({ hasText: reference })).toBeVisible();
    await expect(staff.getByRole("article").getByText("Acknowledged", { exact: true })).toBeVisible();
    await staff.screenshot({ path: testInfo.outputPath("04-staff-acknowledgement-en.png"), fullPage: true });
  } finally {
    await staffContext.close();
  }

  await writeFile(path.join(runDir, "browser-done"), "passed\n");
});
