import { expect, test, type Page } from "@playwright/test";
import axe from "axe-core";

const DISCLAIMER_EN = "Branch insurance acceptance reflects current clinic terms only and does not guarantee individual policy coverage.";
const DISCLAIMER_AR = "قبول التأمين في الفرع يعكس شروط العيادة الحالية فقط ولا يضمن تغطية وثيقتك الشخصية.";

const cardMaadi = {
  id: "11111111-1111-4111-8111-111111111111",
  doctor_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  doctor: { ar: "د. مريم حسن", en: "Dr. Mariam Hassan" },
  clinic_id: "22222222-2222-4222-8222-222222222222",
  clinic: { ar: "عيادة النيل", en: "Nile Care Clinic" },
  branch_id: "33333333-3333-4333-8333-333333333333",
  branch: { ar: "فرع المعادي", en: "Maadi Branch" },
  area: { code: "cairo-maadi", ar: "المعادي - القاهرة", en: "Maadi, Cairo", governorate: "cairo" },
  governorate: { code: "cairo", ar: "القاهرة", en: "Cairo" },
  tz: "Africa/Cairo",
  phone: "+20224001111",
  address: { street_ar: "شارع ٩", street_en: "Road 9" },
  lat: 29.9602,
  lon: 31.2569,
  specialties: [{ code: "cardiology", ar: "أمراض القلب", en: "Cardiology" }],
  gender: "female",
  service_type: "new_visit",
  service: { ar: "كشف جديد", en: "New consultation" },
  minutes: 30,
  amount_minor: 45000,
  currency: "EGP",
  distance_km: null as number | null,
  insurers: [
    {
      code: "nextcare-eg",
      name_ar: "نيكست كير مصر",
      name_en: "NextCare Egypt",
      effective_from: "2026-12-01",
      effective_until: "2027-01-31",
      terms: "Outpatient card accepted; co-pay depends on individual policy.",
      coverage_disclaimer: DISCLAIMER_EN,
    },
  ],
  rating: null,
};

const cardNasr = {
  ...cardMaadi,
  id: "11111111-1111-4111-8111-222222222222",
  branch_id: "33333333-3333-4333-8333-444444444444",
  branch: { ar: "فرع مدينة نصر", en: "Nasr City Branch" },
  area: { code: "cairo-nasr", ar: "مدينة نصر - القاهرة", en: "Nasr City, Cairo", governorate: "cairo" },
  lat: 30.0561,
  lon: 31.3301,
  amount_minor: 48000,
  insurers: [],
};

async function checkScreen(page: Page, direction: string) {
  await expect(page.locator("html")).toHaveAttribute("dir", direction);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 4)).toBe(true);
  await page.addScriptTag({ content: axe.source });
  const failures = await page.evaluate(async () => {
    const run = await window.axe.run(document, {
      runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"] },
    });
    return run.violations.map(({ id, impact }) => ({ id, impact }));
  });
  expect(failures).toEqual([]);
}

test("US1 Arabic mobile: refusing location keeps eligible practices accessible, 200% zoom, forced-colors, and pin focus", async ({ page }, info) => {
  await page.setViewportSize({ width: 320, height: 740 });
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "geolocation", {
      configurable: true,
      value: {
        getCurrentPosition: (_ok: PositionCallback, err?: PositionErrorCallback) => {
          err?.({ code: 1, message: "Permission denied", PERMISSION_DENIED: 1, POSITION_UNAVAILABLE: 2, TIMEOUT: 3 });
        },
      },
    });
  });

  await page.route("**/api/v1/directory/insurers", (route) => route.fulfill({
    json: { items: [{ code: "nextcare-eg", name_ar: "نيكست كير مصر", name_en: "NextCare Egypt" }] },
  }));

  const arCardMaadi = {
    ...cardMaadi,
    insurers: [{ ...cardMaadi.insurers[0], coverage_disclaimer: DISCLAIMER_AR }],
  };
  await page.route("**/api/v1/directory/local-doctors**", (route) => {
    const url = new URL(route.request().url());
    const area = url.searchParams.get("area");
    const items = area === "cairo-maadi" ? [arCardMaadi] : [arCardMaadi, cardNasr];
    return route.fulfill({
      json: {
        mode: "manual_area",
        location_retained: false,
        ratings_available: false,
        visit_date: "2026-12-30",
        coverage_disclaimer: DISCLAIMER_AR,
        items,
      },
    });
  });
  await page.route("**/api/v1/directory/nearby", async (route) => {
    const body = route.request().postDataJSON();
    expect(body.location_consent).toBe(false);
    expect(body.lat).toBeUndefined();
    expect(body.lon).toBeUndefined();
    await route.fulfill({
      json: {
        mode: "manual_area",
        location_retained: false,
        ratings_available: false,
        visit_date: "2026-12-30",
        coverage_disclaimer: DISCLAIMER_AR,
        items: [arCardMaadi, cardNasr],
      },
    });
  });

  await page.goto("/nearby?lang=ar-EG");
  await expect(page.getByRole("heading", { name: "ابحث عن العيادات القريبة وشبكات التأمين" })).toBeVisible();
  // Map viewport must remain LTR even in RTL Arabic mode.
  await expect(page.locator(".ld-map-stage")).toHaveAttribute("dir", "ltr");

  // Visitor clicks location consent and refuses permission -> accessible manual list remains intact.
  await page.getByRole("button", { name: "استخدم موقعي الحالي" }).click();
  await expect(page.getByText("تم رفض الوصول للموقع")).toBeVisible();
  await expect(page.url()).not.toContain("lat=");
  await expect(page.url()).not.toContain("lon=");

  // Choose Cairo / Maadi manually -> eligible practice remains in accessible list.
  await page.getByLabel("المحافظة").selectOption("cairo");
  await page.getByLabel("المنطقة").selectOption("cairo-maadi");
  await page.getByRole("button", { name: "تحديث النتائج" }).click();
  await expect(page.getByRole("heading", { name: "د. مريم حسن" })).toBeVisible();

  // Selecting map pin focuses its corresponding row in the list.
  await page.locator(`button[data-pin-id="${cardMaadi.id}"]`).click();
  await expect(page.locator(`#result-row-${cardMaadi.id}`)).toBeFocused();

  await checkScreen(page, "rtl");
  await page.screenshot({ path: info.outputPath("nearby-ar-320.png"), fullPage: true });

  // Verify 200% text scaling does not introduce horizontal overflow on 320px viewport.
  await page.addStyleTag({ content: "html { font-size: 200% !important; }" });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 4)).toBe(true);
  await page.addStyleTag({ content: "html { font-size: 100% !important; }" });

  // Verify forced-colors mode preserves 0 axe violations.
  await page.emulateMedia({ forcedColors: "active" });
  await checkScreen(page, "rtl");
  await page.emulateMedia({ forcedColors: "none" });
});

test("US2 English desktop: expiring branch insurer filter shows only current branch terms, effective dates, and no coverage promise", async ({ page }, info) => {
  await page.setViewportSize({ width: 1280, height: 860 });
  await page.route("**/api/v1/directory/insurers", (route) => route.fulfill({
    json: { items: [{ code: "nextcare-eg", name_ar: "نيكست كير مصر", name_en: "NextCare Egypt" }] },
  }));
  await page.route("**/api/v1/directory/local-doctors**", (route) => {
    const url = new URL(route.request().url());
    const ins = url.searchParams.get("insurance_code");
    const items = ins === "nextcare-eg" ? [cardMaadi] : [cardMaadi, cardNasr];
    return route.fulfill({
      json: {
        mode: "manual_area",
        location_retained: false,
        ratings_available: false,
        visit_date: "2026-12-30",
        coverage_disclaimer: DISCLAIMER_EN,
        items,
      },
    });
  });

  await page.goto("/nearby?lang=en-EG");
  await expect(page.getByText("Nasr City Branch", { exact: false }).first()).toBeVisible();

  await page.getByLabel("Insurance network", { exact: true }).selectOption("nextcare-eg");
  await page.getByRole("button", { name: "Update results" }).click();

  await expect(page.getByText("Effective 2026-12-01 to 2027-01-31")).toBeVisible();
  await expect(page.getByText("does not guarantee individual policy coverage")).toBeVisible();
  await expect(page.locator("#local-discovery-results").getByText("Nasr City Branch")).toHaveCount(0);

  await checkScreen(page, "ltr");
  await page.screenshot({ path: info.outputPath("nearby-insurer-en-1280.png"), fullPage: true });
});

test("US3 English tablet: unavailable map and unverified reviews keep location-free list working and hide unsupported rating filter", async ({ page }, info) => {
  await page.setViewportSize({ width: 768, height: 900 });
  await page.route("**/api/v1/directory/insurers", (route) => route.fulfill({
    json: { items: [{ code: "nextcare-eg", name_ar: "نيكست كير مصر", name_en: "NextCare Egypt" }] },
  }));
  await page.route("**/api/v1/directory/local-doctors**", (route) => route.fulfill({
    json: {
      mode: "manual_area",
      location_retained: false,
      ratings_available: false,
      visit_date: "2026-12-30",
      coverage_disclaimer: DISCLAIMER_EN,
      items: [cardMaadi, cardNasr],
    },
  }));

  await page.goto("/nearby?lang=en-EG&map=unavailable");
  await expect(page.getByText("Map preview is unavailable")).toBeVisible();
  await expect(page.locator(".ld-map-stage")).toHaveCount(0);
  // Unsupported rating filter MUST stay completely hidden when ratings_available is false.
  await expect(page.getByLabel("Minimum verified rating")).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Dr. Mariam Hassan" }).first()).toBeVisible();

  await checkScreen(page, "ltr");
  await page.screenshot({ path: info.outputPath("nearby-map-unavailable-en-768.png"), fullPage: true });
});
