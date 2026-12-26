import { test, expect } from "@playwright/test";

const patient = { status: "approved", patient_id: "12345678", full_name: "Synthetic Patient" };
const token = "synthetic-test-token";
const auth = { access_token: token, patient };

async function mockApi(page: import("@playwright/test").Page) {
  await page.route("**/api/**", async route => {
    const url = new URL(route.request().url());
    const headers = route.request().headers();
    expect(headers["x-api-key"]).toBeUndefined();
    if (url.pathname.endsWith("/login") || url.pathname.endsWith("/register")) {
      return route.fulfill({ json: auth, status: url.pathname.endsWith("/register") ? 201 : 200 });
    }
    expect(headers.authorization).toBe("Bearer " + token);
    if (url.pathname.endsWith("/me")) return route.fulfill({ json: { patient } });
    if (url.pathname.endsWith("/sessions")) return route.fulfill({ json: { sessions: [] } });
    if (url.pathname.endsWith("/logout")) return route.fulfill({ json: { status: "ok" } });
    if (url.pathname.endsWith("/execute")) return route.fulfill({ json: {
      messages: [{ type: "ai", content: [{ type: "text", text: "Synthetic reply" }] }]
    } });
    return route.fulfill({ status: 404, json: {} });
  });
}

test("a delayed reply cannot enter a new chat", async ({ page }) => {
  await mockApi(page);
  await page.addInitScript(value => sessionStorage.setItem("caredesk.patient.token", value), token);
  let release!: () => void;
  const pending = new Promise<void>(resolve => { release = resolve; });
  await page.route("**/api/patient/execute", async route => {
    if (route.request().postDataJSON().messages === "Earlier") await pending;
    await route.fulfill({ json: { messages: [{ type: "ai", content: route.request().postDataJSON().messages + " reply" }] } })
      .catch(() => {});
  });
  await page.goto("/");
  await page.locator("textarea").fill("Earlier");
  const sent = page.waitForRequest("**/api/patient/execute");
  await page.locator("textarea").press("Enter");
  await sent;
  await page.getByRole("button", { name: "New chat" }).click();
  release();
  await page.locator("textarea").fill("Later");
  await page.locator("textarea").press("Enter");
  await expect(page.getByText("Later reply")).toBeVisible();
  await expect(page.getByText("Earlier reply")).toHaveCount(0);
});

test("development proxy denies private and unknown routes", async ({ request }) => {
  for (const path of ["/staff/login", "/api/staff/login", "/api/execute", "/api/patients/me/sessions/a/b", "/api/patients/me/other"]) {
    expect((await request.get(path)).status()).toBe(404);
  }
});

for (const width of [1280, 800, 360]) {
  test("persistent conversation history at " + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await mockApi(page);
    const chats = new Map<string, string[]>();
    const sent: string[] = [];
    await page.route("**/api/patient/execute", route => {
      const { session_id, messages } = route.request().postDataJSON();
      sent.push(session_id);
      chats.set(session_id, [...(chats.get(session_id) ?? []), messages, "Answer " + messages]);
      return route.fulfill({ json: { session_id, messages: [{ type: "ai", content: "Answer " + messages }] } });
    });
    await page.route("**/api/patients/me/sessions**", route => {
      expect(route.request().headers().authorization).toBe("Bearer " + token);
      const id = new URL(route.request().url()).pathname.split("/").pop()!;
      if (id === "sessions") return route.fulfill({ json: {
        sessions: [...chats].map(([session_id, rows]) => ({
          session_id, title: rows[0], updated_at: "2026-12-26T10:00:00Z",
        })),
      } });
      if (route.request().method() === "DELETE") {
        chats.delete(id);
        return route.fulfill({ json: { status: "deleted" } });
      }
      return route.fulfill({ json: {
        messages: chats.get(id)!.map((content, i) => ({ id: i, role: i % 2 ? "assistant" : "user", content })),
      } });
    });
    await page.addInitScript(value => sessionStorage.setItem("caredesk.patient.token", value), token);
    await page.goto("/");
    const send = async (text: string) => {
      await page.locator("textarea").fill(text);
      await page.locator("textarea").press("Enter");
      await expect(page.getByText("Answer " + text, { exact: true })).toBeVisible();
    };
    await send("First topic");
    await page.getByRole("button", { name: "New chat" }).click();
    await send("Second topic");
    if (width === 360) await page.locator(".history-toggle").click();
    const first = page.locator(".history-open").filter({ hasText: "First topic" });
    await first.press("Enter");
    await expect(page.getByText("Answer First topic")).toBeVisible();
    await expect(first).toHaveAttribute("aria-current", "true");
    await expect(page.getByText("Answer Second topic")).toHaveCount(0);
    await send("Follow up");
    expect(sent[0]).toBe(sent[2]);
    expect(sent[0]).not.toBe(sent[1]);
    await page.reload();
    await expect(page.getByText("Answer Follow up")).toBeVisible();
    if (width === 360) await page.locator(".history-toggle").click();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    await page.getByRole("button", { name: "Switch language" }).click();
    await expect(page.getByRole("button", { name: "محادثة جديدة" })).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    page.once("dialog", dialog => dialog.accept());
    await page.getByRole("button", { name: "حذف المحادثة — First topic" }).click();
    await expect(first).toHaveCount(0);
    await expect(page.getByText("Answer Follow up")).toHaveCount(0);
    expect(chats.size).toBe(1);
    expect(await page.evaluate(() => JSON.stringify(localStorage))).not.toContain("First topic");
  });

  test("auth is responsive and bilingual at " + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    await page.getByRole("button", { name: "Switch language" }).filter({ visible: true }).click();
    await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  });
}

test("registration and logout use the API; Gemini text blocks render", async ({ page }) => {
  await mockApi(page);
  await page.goto("/");
  await page.getByRole("button", { name: "Create account", exact: true }).first().click();
  await page.getByLabel("Full name").fill("Synthetic Patient");
  await page.getByLabel("Email address").fill("test@example.test");
  await page.getByLabel("Password", { exact: true }).fill("Synthetic-password-123");
  await page.getByLabel("Confirm password").fill("Different-password-123");
  await page.getByRole("button", { name: "Create my account" }).click();
  await expect(page.getByRole("alert")).toContainText("Passwords do not match");
  await page.getByLabel("Confirm password").fill("Synthetic-password-123");
  await page.getByRole("button", { name: "Create my account" }).click();
  await expect(page.getByRole("heading", { name: "Welcome, Synthetic" })).toBeVisible();
  await page.getByRole("textbox", { name: "Type your message..." }).fill("Hello");
  await page.getByRole("button", { name: "Send message" }).click();
  await expect(page.getByText("Synthetic reply")).toBeVisible();
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
  expect(await page.evaluate(() => sessionStorage.getItem("caredesk.patient.token"))).toBeNull();
});

test("expired session never displays cached patient identity", async ({ page }) => {
  await page.addInitScript(() => {
    sessionStorage.setItem("caredesk.patient.token", "expired");
    sessionStorage.setItem("caredesk.patient.profile", JSON.stringify({full_name: "Stale Patient", patient_id: "99999999"}));
  });
  await page.route("**/api/patients/me", route => route.fulfill({status:401,json:{}}));
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
  await expect(page.getByText("Stale Patient")).toHaveCount(0);
  expect(await page.evaluate(() => sessionStorage.getItem("caredesk.patient.profile"))).toBeNull();
});

test("keyboard focus and password visibility", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("Tab");
  await expect(page.locator(":focus-visible")).toBeVisible();
  const password = page.getByLabel("Password", {exact:true});
  await expect(password).toHaveAttribute("type","password");
  await page.getByRole("button", {name:"Show password"}).click();
  await expect(password).toHaveAttribute("type","text");
  await page.getByRole("button", {name:"Hide password"}).click();
  await expect(password).toHaveAttribute("type","password");
});

test("late chat reply cannot appear after logout and another sign-in", async ({ page }) => {
  await mockApi(page);
  let release: () => void = () => {};
  const pending = new Promise<void>(resolve => { release = resolve; });
  await page.route("**/api/patient/execute", async route => {
    await pending;
    await route.fulfill({json:{messages:[{type:"ai",content:"Old private reply"}]}}).catch(() => {});
  });
  await page.goto("/");
  const login = async () => {
    await page.getByLabel("Email address").fill("test@example.test");
    await page.getByLabel("Password", {exact:true}).fill("Synthetic-password-123");
    await page.getByRole("button", {name:"Sign in to CareDesk"}).click();
    await expect(page.getByRole("heading", {name:"Welcome, Synthetic"})).toBeVisible();
  };
  await login();
  await page.getByRole("textbox", {name:"Type your message..."}).fill("Private question");
  const request = page.waitForRequest("**/api/patient/execute");
  await page.getByRole("button", {name:"Send message"}).click();
  await request;
  await page.getByRole("button", {name:"Sign out"}).click();
  await expect(page.getByRole("heading", {name:"Welcome back"})).toBeVisible();
  await login();
  release();
  await expect(page.getByText("Old private reply")).toHaveCount(0);
  await expect(page.getByText("Private question")).toHaveCount(0);
});

test("language persists and API errors translate without leaking raw details", async ({page}) => {
  await page.route("**/api/patients/login", route => route.fulfill({status:401,json:{error:{code:"invalid_credentials",message:"INTERNAL_DETAIL_SHOULD_NOT_RENDER"}}}));
  await page.goto("/");
  await page.getByLabel("Email address").fill("test@example.test");
  await page.getByLabel("Password", {exact:true}).fill("Synthetic-password-123");
  await page.getByRole("button",{name:"Sign in to CareDesk"}).click();
  await expect(page.getByRole("alert")).toContainText("Email or password is incorrect.");
  await page.getByRole("button",{name:"Switch language"}).filter({visible:true}).click();
  await expect(page.getByRole("alert")).toContainText("البريد الإلكتروني أو كلمة المرور غير صحيحة.");
  await expect(page.getByText("INTERNAL_DETAIL_SHOULD_NOT_RENDER")).toHaveCount(0);
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("lang","ar");
  await expect(page.locator("html")).toHaveAttribute("dir","rtl");
});

test("patient ID is masked by default and language switch keeps chat", async ({page}) => {
  await mockApi(page);
  await page.goto("/");
  await page.getByLabel("Email address").fill("test@example.test");
  await page.getByLabel("Password",{exact:true}).fill("Synthetic-password-123");
  await page.getByRole("button",{name:"Sign in to CareDesk"}).click();
  await expect(page.getByRole("heading",{name:"Welcome, Synthetic"})).toBeVisible();
  await expect(page.getByText("12345678",{exact:true})).toHaveCount(0);
  await page.getByRole("button",{name:"Show patient ID"}).click();
  await expect(page.getByText("12345678",{exact:true})).toBeVisible();
  await page.getByRole("button",{name:"Hide patient ID"}).click();
  await expect(page.getByText("12345678",{exact:true})).toHaveCount(0);
  await page.getByRole("textbox",{name:"Type your message..."}).fill("Hello");
  await page.getByRole("button",{name:"Send message"}).click();
  await expect(page.getByText("Synthetic reply")).toBeVisible();
  await page.getByRole("button",{name:"Switch language"}).click();
  await expect(page.locator("html")).toHaveAttribute("dir","rtl");
  await expect(page.getByText("Synthetic reply")).toBeVisible();
  await page.getByRole("button",{name:"تسجيل الخروج"}).click();
  await expect(page.getByText("Synthetic reply")).toHaveCount(0);
});

test("password reset request and confirm flow works end to end", async ({ page }) => {
  await page.route("**/api/patients/password-reset/request", route =>
    route.fulfill({ status: 202, json: { status: "accepted" } })
  );
  await page.route("**/api/patients/password-reset/confirm", route =>
    route.fulfill({ status: 200, json: { status: "password_reset" } })
  );

  await page.goto("/");
  await page.getByRole("button", { name: "Forgot password?" }).click();
  await expect(page.getByRole("heading", { name: "Reset your password" })).toBeVisible();
  await page.getByLabel("Email address").fill("test@example.test");
  await page.getByRole("button", { name: "Send recovery instructions" }).click();
  await expect(page.getByRole("status")).toContainText("recovery instructions have been queued");

  await page.getByRole("button", { name: "I already have a recovery token" }).click();
  await expect(page.getByRole("heading", { name: "Set a new password" })).toBeVisible();
  await page.getByLabel("Recovery token").fill("synthetic-reset-token-12345678");
  await page.getByLabel("New password", { exact: true }).fill("New-strong-password-123");
  await page.getByLabel("Confirm password").fill("New-strong-password-123");
  await page.getByRole("button", { name: "Update password" }).click();
  await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
  await expect(page.getByRole("status")).toContainText("password has been updated");
});

test("patient can export data and delete account with two-step confirmation", async ({ page }) => {
  let deleteCalled = false;
  await page.route("**/api/**", async route => {
    const url = new URL(route.request().url());
    const method = route.request().method();
    if (url.pathname.endsWith("/login")) return route.fulfill({ json: auth, status: 200 });
    if (url.pathname.endsWith("/me/export")) {
      return route.fulfill({ json: { account: patient, active_session_count: 1 }, status: 200 });
    }
    if (url.pathname.endsWith("/me") && method === "DELETE") {
      deleteCalled = true;
      return route.fulfill({ json: { status: "deleted" }, status: 200 });
    }
    if (url.pathname.endsWith("/me")) return route.fulfill({ json: { patient }, status: 200 });
    return route.fulfill({ status: 404, json: {} });
  });

  await page.goto("/");
  await page.getByLabel("Email address").fill("test@example.test");
  await page.getByLabel("Password", { exact: true }).fill("Synthetic-password-123");
  await page.getByRole("button", { name: "Sign in to CareDesk" }).click();
  await expect(page.getByRole("heading", { name: "Welcome, Synthetic" })).toBeVisible();

  await page.getByRole("button", { name: "Export my data" }).click();
  await expect(page.getByRole("status")).toContainText("export has been downloaded");

  await page.getByRole("button", { name: "Delete account" }).click();
  await expect(page.getByRole("alertdialog")).toBeVisible();
  await page.getByRole("button", { name: "Confirm delete" }).click();
  await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
  expect(deleteCalled).toBeTruthy();
  expect(await page.evaluate(() => sessionStorage.getItem("caredesk.patient.token"))).toBeNull();
});
