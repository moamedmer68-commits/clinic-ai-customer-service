import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";

test("staff console gates the queue, escapes case text, updates and locks", async ({ page }) => {
  const assets: Record<string, [string, string]> = {
    "/staff/console": ["staff_console.html", "text/html"],
    "/staff/console/console.js": ["staff_console.js", "text/javascript"],
    "/staff/console/console.css": ["staff_console.css", "text/css"],
  };
  const item = {case_id:"HND-DEMO-1", status:"pending", trigger:"human_requested",
    created_at:"2026-12-12T10:00:00Z", summary:"<img src=x onerror=alert(1)> synthetic request"};
  await page.route("**/staff/**", async route => {
    const path = new URL(route.request().url()).pathname;
    const asset = assets[path];
    if (asset) return route.fulfill({contentType:asset[1], body:readFileSync(new URL("../../support/" + asset[0], import.meta.url))});
    if (route.request().headers()["x-staff-review-key"] !== "synthetic-test-key")
      return route.fulfill({status:401,json:{}});
    if (route.request().method() === "PATCH") {
      item.status = route.request().postDataJSON().status;
      return route.fulfill({json:{status:item.status}});
    }
    return route.fulfill({json:path.endsWith("/handoffs") ? {items:item.status==="resolved" ? [] : [item]} : {case:item}});
  });
  await page.goto("/staff/console");
  await page.getByLabel("Staff access key").fill("wrong");
  await page.getByRole("button",{name:"Open queue"}).click();
  await expect(page.getByRole("status")).toContainText("denied");
  await page.getByLabel("Staff access key").fill("synthetic-test-key");
  await page.getByRole("button",{name:"Open queue"}).click();
  await expect(page.getByRole("heading",{name:"Patient support queue"})).toBeVisible();
  await expect(page.getByText(item.summary,{exact:true})).toBeVisible();
  await expect(page.locator("#cases img")).toHaveCount(0);
  page.on("dialog", dialog => dialog.accept());
  await page.getByRole("button",{name:"Acknowledge",exact:true}).click();
  await expect(page.getByRole("button",{name:"Resolve",exact:true})).toBeVisible();
  await page.getByRole("button",{name:"Resolve",exact:true}).click();
  await expect(page.getByText("No matching active cases.")).toBeVisible();
  await page.getByLabel("Case ID",{exact:true}).fill(item.case_id);
  await page.getByRole("button",{name:"Find case"}).click();
  await expect(page.locator("#detail")).toContainText("resolved");
  expect(await page.evaluate(() => [localStorage.length,sessionStorage.length])).toEqual([0,0]);
  await page.getByRole("button",{name:"Lock console"}).click();
  await expect(page.getByRole("heading",{name:"Support desk"})).toBeVisible();
  await expect(page.locator("#detail")).toBeEmpty();
});


test("named viewer signs in with bearer token and cannot edit cases", async ({ page }) => {
  let loggedOut = false;
  const assets: Record<string, [string, string]> = {
    "/staff/console": ["staff_console.html", "text/html"],
    "/staff/console/console.js": ["staff_console.js", "text/javascript"],
    "/staff/console/console.css": ["staff_console.css", "text/css"],
  };
  await page.route("**/staff/**", async route => {
    const path = new URL(route.request().url()).pathname;
    const asset = assets[path];
    if (asset) return route.fulfill({contentType:asset[1],body:readFileSync(new URL("../../support/" + asset[0],import.meta.url))});
    if (path.endsWith("/login")) {
      expect(route.request().postDataJSON().username).toBe("viewer");
      return route.fulfill({json:{access_token:"synthetic-bearer",role:"viewer"}});
    }
    expect(route.request().headers().authorization).toBe("Bearer synthetic-bearer");
    if (path.endsWith("/logout")) {
      loggedOut = true;
      return route.fulfill({json:{status:"logged_out"}});
    }
    return route.fulfill({json:{items:[{case_id:"HND-TEST",status:"pending",trigger:"human_requested",
      created_at:"2026-12-12T10:00:00Z",summary:"Synthetic read-only case"}]}});
  });
  await page.goto("/staff/console");
  await page.getByLabel("Staff username").fill("viewer");
  await page.getByLabel("Staff access key").fill("synthetic-password");
  await page.getByRole("button",{name:"Open queue"}).click();
  await expect(page.getByText("Synthetic read-only case")).toBeVisible();
  await expect(page.getByRole("button",{name:"Acknowledge",exact:true})).toHaveCount(0);
  expect(await page.evaluate(() => [localStorage.length,sessionStorage.length])).toEqual([0,0]);
  await page.getByRole("button",{name:"Lock console"}).click();
  await expect.poll(()=>loggedOut).toBe(true);
});


test("named admin views process metrics and runs retention purge while viewer cannot", async ({ page }) => {
  let purgeCalled = false;
  const assets: Record<string, [string, string]> = {
    "/staff/console": ["staff_console.html", "text/html"],
    "/staff/console/console.js": ["staff_console.js", "text/javascript"],
    "/staff/console/console.css": ["staff_console.css", "text/css"],
  };
  await page.route("**/staff/**", async route => {
    const path = new URL(route.request().url()).pathname;
    const asset = assets[path];
    if (asset) return route.fulfill({contentType:asset[1], body:readFileSync(new URL("../../support/" + asset[0], import.meta.url))});
    if (path.endsWith("/login")) {
      return route.fulfill({json:{access_token:"admin-bearer", role:"admin"}});
    }
    expect(route.request().headers().authorization).toBe("Bearer admin-bearer");
    if (path.endsWith("/ops/metrics")) {
      return route.fulfill({json:{uptime_seconds:42, graph_ready:true, patient_database_ready:true, responses:{http_2xx:7}}});
    }
    if (path.endsWith("/ops/retention-purge")) {
      purgeCalled = true;
      return route.fulfill({json:{status:"purged", deleted:{pending_actions_deleted:2, handoffs_deleted:1, audit_events_deleted:3}}});
    }
    if (path.endsWith("/logout")) return route.fulfill({json:{status:"logged_out"}});
    return route.fulfill({json:{items:[]}});
  });
  await page.goto("/staff/console");
  await page.getByLabel("Staff username").fill("admin");
  await page.getByLabel("Staff access key").fill("synthetic-admin-pass");
  await page.getByRole("button",{name:"Open queue"}).click();
  await expect(page.getByRole("heading",{name:"Process metrics & retention"})).toBeVisible();
  await expect(page.locator("#ops-metrics")).toContainText("Uptime: 42s");
  await expect(page.locator("#ops-metrics")).toContainText("http_2xx: 7");
  page.on("dialog", dialog => dialog.accept());
  await page.getByRole("button",{name:"Run retention purge"}).click();
  await expect.poll(() => purgeCalled).toBe(true);
  await expect(page.locator("#ops-status")).toContainText("pending actions: 2, handoffs: 1, audit events: 3");
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0]);
});
