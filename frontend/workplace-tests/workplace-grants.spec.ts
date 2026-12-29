import { expect, test, type Page } from "@playwright/test";
import axe from "axe-core";

const east = {
  clinic_id: "24a69350-f6a6-432c-96b4-b3d4404359aa",
  branch_id: "ee832937-cbc6-4238-a3de-d3fcf947e5fd",
  clinic_label: { en: "Lotus Clinic", ar: "عيادة اللوتس" },
  branch_label: { en: "East Branch", ar: "الفرع الشرقي" },
  role_codes: ["clinic_manager"],
};
const west = {
  ...east,
  branch_id: "f6901a14-d3e7-4b58-9a41-f10965b86404",
  branch_label: { en: "West Branch", ar: "الفرع الغربي" },
  role_codes: ["receptionist"],
};
const invite = {
  id: "8d398e83-6028-4ee1-a109-85b8c7b661d7",
  clinic_id: east.clinic_id,
  branch_id: east.branch_id,
  clinic_label: east.clinic_label,
  branch_label: east.branch_label,
  role: "receptionist",
  expires_at: "2026-12-29T14:00:00Z",
  status: "pending",
};
const member = {
  id: "e470acf9-bda5-4d7a-bd1b-e8c434c8275e",
  display_name: "Mona Hassan",
  revision: 8,
  grants: [{ id: "07765110-bcb1-41ca-9023-3baa52ebd7a8", role: "receptionist", branch_id: east.branch_id }],
};
const proof = "synthetic_0123456789abcdef_0123456789abcdef";
const staff = {
  status: "authenticated",
  user: { id: "3ec5564b-6713-43c4-ba66-5761d48832a8", display_name: "Staff example" },
  session: { mfa_verified: true },
  csrf_token: "synthetic-csrf",
};

async function mockStaff(page: Page, options: {
  workplaces: () => (typeof east)[]; members?: () => typeof member[]; invitations?: () => (typeof invite & { can_approve?: boolean })[];
  failUpdate?: boolean; failApprove?: boolean; onApprove?: () => void; mfa?: boolean;
}) {
  let accepted = false;
  const commands: { path: string; body: unknown }[] = [];
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const method = request.method();
    const protectedWrite = method !== "GET" && !path.includes("/auth/");
    if (protectedWrite) {
      expect(request.headers()["x-csrf-token"]).toBe(staff.csrf_token);
      expect(request.headers().authorization).toBeUndefined();
    }
    if (method !== "GET") {
      commands.push({ path, body: request.postDataJSON() });
    }
    const json = (value: unknown, status = 200) => route.fulfill({ json: value, status });
    if (path.endsWith("/auth/login")) {
      expect(request.postDataJSON().audience).toBe("staff");
      return options.mfa ? json({ status: "mfa_required", challenge_token: "synthetic-mfa-challenge" }, 202) : json(staff);
    }
    if (path.endsWith("/auth/mfa/verify")) {
      expect(request.postDataJSON().challenge_token).toBe("synthetic-mfa-challenge");
      return json(staff);
    }
    if (path.endsWith("/auth/logout")) return route.fulfill({ status: 204 });
    if (path.endsWith("/me/workplaces")) return json({ items: options.workplaces() });
    if (path.endsWith("/members") && method === "GET") {
      expect(url.searchParams.get("branch_id")).toBe(east.branch_id);
      return json({ items: options.members?.() ?? [member] });
    }
    if (/\/members\//.test(path) && method === "PATCH") {
      expect(request.headers()["if-match"]).toBe('"' + member.revision + '"');
      expect(request.headers()["idempotency-key"]).toBeTruthy();
      return options.failUpdate ? json({ error: { code: "stale_revision", message: "stale" } }, 412) : json(member);
    }
    if (path.endsWith("/invitations") && method === "GET") return json({ items: options.invitations?.() ?? [invite] });
    if (/\/invitations\/[^/]+\/approve$/.test(path) && method === "POST") {
      expect(request.headers()["idempotency-key"]).toBeTruthy();
      if (options.failApprove) return json({ error: { code: "forbidden", message: "denied" } }, 403);
      options.onApprove?.();
      return json({ ...invite, role: "clinic_manager", status: "pending", can_approve: false });
    }
    if (path.endsWith("/invitations") && method === "POST") {
      expect(request.headers()["idempotency-key"]).toBeTruthy();
      return json(invite, 201);
    }
    if (path.endsWith("/invitations/preview")) {
      expect(request.postDataJSON()).toEqual({ proof });
      return accepted ? json({ error: { code: "conflict", message: "used" } }, 409) : json(invite);
    }
    if (path.endsWith("/invitations/accept")) {
      expect(request.postDataJSON()).toEqual({ proof });
      expect(request.headers()["idempotency-key"]).toBeTruthy();
      if (accepted) return json({ error: { code: "conflict", message: "used" } }, 409);
      accepted = true;
      return json({ ...invite, status: "accepted" });
    }
    if (path.endsWith("/invitations/decline")) return json({ ...invite, status: "declined" });
    throw new Error("Unexpected workplace request: " + method + " " + path);
  });
  return commands;
}

async function signIn(page: Page, locale = "en-EG", mfa = false) {
  await page.goto("/work/select?lang=" + locale);
  await page.locator('[name="email"]').fill("synthetic@example.test");
  await page.locator('[name="password"]').fill("local-synthetic-password");
  await page.locator('form button[type="submit"]').click();
  if (mfa) {
    const code = page.locator('[name="code"]');
    await expect(code).toBeFocused();
    await code.fill("123456");
    await page.locator('form button[type="submit"]').click();
  }
  await expect(page.locator("html")).toHaveAttribute("dir", locale === "ar-EG" ? "rtl" : "ltr");
}

async function assertAccessible(page: Page) {
  await page.addScriptTag({ content: axe.source });
  expect(await page.evaluate(async () => {
    const scanner = (window as Window & { axe: typeof axe }).axe;
    const result = await scanner.run({ runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } });
    return result.violations.map(({ id, nodes }) => ({ id, targets: nodes.map(({ target }) => target) }));
  })).toEqual([]);
  const size = await page.evaluate(() => ({ available: innerWidth, content: document.documentElement.scrollWidth }));
  expect(size.content).toBeLessThanOrEqual(size.available);
}

test("exact recipient reviews destination, changes language without replay and accepts once", async ({ page }, info) => {
  const commands = await mockStaff(page, { workplaces: () => [], mfa: true });
  await page.setViewportSize({ width: 360, height: 850 });
  await signIn(page, "ar-EG", true);
  await page.locator('[name="proof"]').fill(proof);
  await page.getByRole("button", { name: "التحقق من الدعوة" }).click();
  await expect(page.getByText("عيادة اللوتس")).toBeVisible();
  await expect(page.getByText("الفرع الشرقي")).toBeVisible();
  await assertAccessible(page);
  await page.screenshot({ path: info.outputPath("review-ar-EG-360.png"), fullPage: true });

  await page.getByRole("button", { name: "English", exact: true }).click();
  await expect(page.getByText("Lotus Clinic")).toBeVisible();
  const accept = page.getByRole("button", { name: "Accept invitation", exact: true });
  await accept.click();
  const dialog = page.getByRole("dialog", { name: "Accept invitation" });
  await expect(dialog.getByRole("button", { name: "Cancel" })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(accept).toBeFocused();
  expect(commands.filter(({ path }) => path.endsWith("/accept"))).toHaveLength(0);
  await accept.click();
  await dialog.getByRole("button", { name: "Accept invitation" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Invitation accepted" })).toBeVisible();
  expect(commands.filter(({ path }) => path.endsWith("/accept"))).toHaveLength(1);
  await page.getByRole("button", { name: "العربية", exact: true }).click();
  expect(commands.filter(({ path }) => path.endsWith("/accept"))).toHaveLength(1);
  const stored = await page.evaluate(() => JSON.stringify([Object.entries(localStorage), Object.entries(sessionStorage)]));
  expect(stored).not.toContain(proof);
  expect(stored).not.toContain(staff.csrf_token);
});

for (const locale of ["en-EG", "ar-EG"]) {
  test("branch manager sends a bounded invitation and cannot choose raised roles in " + locale, async ({ page }, info) => {
    const commands = await mockStaff(page, { workplaces: () => [east, west] });
    const ar = locale === "ar-EG";
    await page.setViewportSize({ width: ar ? 360 : 1280, height: 900 });
    await signIn(page, locale);
    await expect(page.getByRole("link", { name: /West Branch|الفرع الغربي/ })).toHaveCount(0);
    await page.getByRole("link", { name: /East Branch|الفرع الشرقي/ }).click();
    await expect(page.getByRole("heading", { name: ar ? "أعضاء الفريق" : "Team members" })).toBeVisible();
    await expect(page.locator('select[name="role"] option')).toHaveCount(2);
    await expect(page.locator('option[value="receptionist"]')).toHaveCount(1);
    await expect(page.locator('option[value="doctor"]')).toHaveCount(0);
    await expect(page.locator('option[value="accountant"]')).toHaveCount(0);
    await expect(page.locator('option[value="clinic_manager"]')).toHaveCount(0);
    await expect(page.locator('option[value="clinic_owner"]')).toHaveCount(0);
    await assertAccessible(page);
    await page.screenshot({ path: info.outputPath("team-" + locale + ".png"), fullPage: true });
    await page.locator('[name="recipient_email"]').fill("verified-recipient@example.test");
    await page.locator('select[name="role"]').selectOption("receptionist");
    await page.getByRole("button", { name: ar ? "إرسال الدعوة" : "Send invitation" }).click();
    await expect(page.getByRole("status").filter({ hasText: ar ? "أُنشئت الدعوة" : "Invitation created" })).toBeVisible();
    expect(commands.find(({ path }) => path.endsWith("/invitations"))?.body).toEqual({
      recipient_email: "verified-recipient@example.test", role: "receptionist", resend: false, branch_id: east.branch_id,
    });
  });
}

test("stale edit remains uncommitted and withdrawal clears the prior branch", async ({ page }) => {
  let available = [east, west];
  const commands = await mockStaff(page, { workplaces: () => available, failUpdate: true });
  await signIn(page);
  await page.getByRole("link", { name: /Open team.*East Branch/ }).click();
  await page.getByRole("button", { name: /Manage access.*Mona/ }).click();
  const dialog = page.getByRole("dialog", { name: "Change access" });
  await dialog.getByRole("button", { name: "Confirm" }).click();
  await expect(dialog.getByRole("status")).toContainText("Access changed.");
  await dialog.getByRole("button", { name: "Cancel" }).click();
  available = [west];
  await page.getByRole("button", { name: "Refresh access" }).click();
  await expect(page.getByText("Mona Hassan")).toHaveCount(0);
  await expect(page.getByText("East Branch")).toHaveCount(0);
  await expect(page.getByText("West Branch")).toBeVisible();
  expect(commands.filter(({ path }) => path.includes("/members/"))).toHaveLength(1);
});

test("owner reviews elevated approval, sees server denial safely and approves when authorised", async ({ page }, info) => {
  const ownerEast = { ...east, role_codes: ["clinic_owner"] };
  let deny = true;
  let pendingApproval = {
    ...invite,
    role: "clinic_manager",
    status: "awaiting_approval",
    can_approve: true,
  };
  const commands = await mockStaff(page, {
    workplaces: () => [ownerEast],
    invitations: () => [pendingApproval],
    get failApprove() { return deny; },
    onApprove: () => { pendingApproval = { ...pendingApproval, status: "pending", can_approve: false }; },
  });
  await page.setViewportSize({ width: 1280, height: 900 });
  await signIn(page, "en-EG");
  await page.getByRole("link", { name: /Open team.*East Branch/ }).click();
  await expect(page.locator('select[name="role"] option')).toHaveCount(6);
  await expect(page.getByText("Waiting for approval")).toBeVisible();
  await page.getByRole("button", { name: "Approve invitation" }).click();
  const dialog = page.getByRole("dialog", { name: "Approve invitation" });
  await expect(dialog.getByRole("button", { name: "Cancel" })).toBeFocused();
  await dialog.getByRole("button", { name: "Confirm" }).click();
  await expect(dialog.getByRole("status")).toContainText("cannot complete this action");
  deny = false;
  await dialog.getByRole("button", { name: "Confirm" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Invitation updated" })).toBeVisible();
  await assertAccessible(page);
  await page.screenshot({ path: info.outputPath("owner-approval-en-EG.png"), fullPage: true });
  expect(commands.filter(({ path }) => path.endsWith("/approve"))).toHaveLength(2);
});
