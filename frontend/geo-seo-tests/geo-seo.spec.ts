import { expect, test } from "@playwright/test";

const CLINIC_ID = "11111111-1111-4111-8111-111111111111";
const DOCTOR_ID = "22222222-2222-4222-8222-222222222222";
const BRANCH_ID = "33333333-3333-4333-8333-333333333333";

test("public discovery emits bilingual metadata, hreflang, canonical and JSON-LD", async ({ page }) => {
  await page.route("**/api/v1/directory/**", async (route) => {
    const url = route.request().url();
    if (url.includes("/clinics/nile-care")) {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          id: CLINIC_ID,
          slug: "nile-care",
          name: { ar: "عيادة النيل المعتمدة", en: "Nile Verified Clinic" },
          branches: [{
            id: BRANCH_ID,
            name: { ar: "فرع المعادي", en: "Maadi Branch" },
            area: { code: "cairo-maadi", ar: "المعادي", en: "Maadi", governorate: "cairo" },
            governorate: { code: "cairo", ar: "القاهرة", en: "Cairo" },
            tz: "Africa/Cairo",
            phone: "+20227351111",
            address: { street_ar: "شارع 9", street_en: "Road 9" },
          }],
          offerings: [],
        }),
      });
      return;
    }
    if (url.includes(`/doctors/${DOCTOR_ID}`)) {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          id: DOCTOR_ID,
          name: { ar: "د. سارة منصور", en: "Dr. Sara Mansour" },
          offerings: [{
            id: "44444444-4444-4444-8444-444444444444",
            doctor_id: DOCTOR_ID,
            doctor: { ar: "د. سارة منصور", en: "Dr. Sara Mansour" },
            clinic_id: CLINIC_ID,
            clinic: { ar: "عيادة النيل المعتمدة", en: "Nile Verified Clinic" },
            branch_id: BRANCH_ID,
            branch: { ar: "فرع المعادي", en: "Maadi Branch" },
            area: { code: "cairo-maadi", ar: "المعادي", en: "Maadi", governorate: "cairo" },
            governorate: { code: "cairo", ar: "القاهرة", en: "Cairo" },
            tz: "Africa/Cairo",
            specialties: [{ code: "dermatology", ar: "جلدية", en: "Dermatology" }],
            qualifications: [],
            service_type: "new_visit",
            service: { ar: "كشف جلدية", en: "Dermatology Visit" },
            minutes: 20,
            amount_minor: 35000,
            currency: "EGP",
            next_time: null,
          }],
        }),
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ items: [], next_cursor: null, date_enabled: false }),
    });
  });

  // 1. Arabic home directory
  await page.goto("/?lang=ar-EG");
  await expect(page.locator('meta[name="robots"]')).toHaveAttribute("content", "index, follow");
  await expect(page.locator('link[rel="canonical"]')).toHaveAttribute("href", /\/$/);
  await expect(page.locator('link[rel="alternate"][hreflang="ar-EG"]')).toHaveAttribute("href", /\?lang=ar-EG$/);
  await expect(page.locator('link[rel="alternate"][hreflang="en"]')).toHaveAttribute("href", /\?lang=en$/);
  const homeLd = JSON.parse((await page.locator('script#caredesk-jsonld').textContent()) ?? "{}");
  expect(homeLd["@graph"].map((n: { "@type": string }) => n["@type"])).toEqual(["MedicalOrganization", "FAQPage"]);

  // 2. Verified clinic page emits MedicalClinic + BreadcrumbList JSON-LD
  await page.goto("/clinics/nile-care?lang=en");
  await expect(page.getByRole("heading", { name: "Nile Verified Clinic" })).toBeVisible();
  const clinicLd = JSON.parse((await page.locator('script#caredesk-jsonld').textContent()) ?? "{}");
  expect(clinicLd["@graph"].map((n: { "@type": string }) => n["@type"])).toEqual(["MedicalClinic", "BreadcrumbList"]);
  expect(clinicLd["@graph"][0].name).toBe("Nile Verified Clinic");

  // 3. Verified doctor page emits Physician + BreadcrumbList JSON-LD
  await page.goto(`/doctors/${DOCTOR_ID}?lang=ar-EG`);
  await expect(page.getByRole("heading", { name: "د. سارة منصور" })).toBeVisible();
  const doctorLd = JSON.parse((await page.locator('script#caredesk-jsonld').textContent()) ?? "{}");
  expect(doctorLd["@graph"].map((n: { "@type": string }) => n["@type"])).toEqual(["Physician", "BreadcrumbList"]);
  expect(doctorLd["@graph"][0].medicalSpecialty).toContain("جلدية");
});

test("private patient, staff and admin routes enforce noindex and strip public JSON-LD", async ({ page }) => {
  for (const privatePath of ["/me/visits", "/work/today", "/admin"]) {
    await page.goto(privatePath);
    await expect(page.locator('meta[name="robots"]')).toHaveAttribute("content", "noindex, nofollow");
    await expect(page.locator('script#caredesk-jsonld')).toHaveCount(0);
    await expect(page.locator('link[rel="canonical"]')).toHaveCount(0);
  }
});
