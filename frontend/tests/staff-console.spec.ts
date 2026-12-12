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
