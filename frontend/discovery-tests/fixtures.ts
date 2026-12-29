import { expect, type Page } from "@playwright/test";
import axe from "axe-core";

export const clinicId = "11111111-1111-4111-8111-111111111111";
export const doctorId = "22222222-2222-4222-8222-222222222222";
export const secondDoctorId = "33333333-3333-4333-8333-333333333333";
export const firstId = "44444444-4444-4444-8444-444444444444";
export const secondId = "55555555-5555-4555-8555-555555555555";

const name = { en: "Dr. Sara Adel", ar: "د. سارة عادل" };
const clinicName = { en: "Jasmine Medical Practice", ar: "عيادة الياسمين" };
const cairo = { code: "cairo", en: "Cairo", ar: "القاهرة" };
const area = { code: "nasr", en: "Nasr City", ar: "مدينة نصر", governorate: "cairo" };
const specialty = { code: "cardiology", en: "Cardiology", ar: "القلب" };
const east = {
  id: "east",
  name: { en: "East branch", ar: "فرع الشرق" },
  area,
  governorate: cairo,
  tz: "Africa/Cairo",
  address: { street_en: "Garden Street", street_ar: "شارع الحديقة" },
  phone: null,
};
const west = { ...east, id: "west", name: { en: "West branch", ar: "فرع الغرب" } };
const first = {
  id: firstId, doctor_id: doctorId, doctor: name, clinic_id: clinicId, clinic: clinicName,
  branch_id: east.id, branch: east.name, area, governorate: cairo, tz: "Africa/Cairo",
  specialties: [specialty], qualifications: [{ title: "Cardiology", institution: "Synthetic Institute" }],
  service_type: "first", service: { en: "First visit", ar: "كشف أول" }, minutes: 30,
  amount_minor: 17500, currency: "EGP", next_time: null,
};
const second = {
  ...first, id: secondId, doctor_id: secondDoctorId, branch_id: west.id, branch: west.name,
  service_type: "follow-up", service: { en: "Follow-up", ar: "متابعة" }, amount_minor: null, currency: null,
};
const westOffering = {
  ...first, id: "66666666-6666-4666-8666-666666666666", branch_id: west.id,
  branch: west.name, amount_minor: 22500,
};
const listing = { id: clinicId, slug: "jasmine-practice", name: clinicName, branches: [east, west] };

export async function fixtureDirectory(page: Page) {
  const state = { suspended: false, queries: [] as URLSearchParams[] };
  await page.route("**/api/v1/directory/**", async (route) => {
    const url = new URL(route.request().url());
    const [, , , , kind, id] = url.pathname.split("/");
    const query = url.searchParams;
    if (kind === "specializations") return route.fulfill({ json: { items: [specialty] } });
    if (kind === "areas") return route.fulfill({ json: { items: [area] } });
    if (kind === "governorates") return route.fulfill({ json: { items: [cairo] } });
    if (query.has("date") || query.get("sort") === "earliest") {
      return route.fulfill({ status: 503, json: { error: { code: "availability_unavailable" } } });
    }
    if (kind === "clinics") {
      if (id && state.suspended) return route.fulfill({ status: 404, json: { error: { code: "not_found" } } });
      if (id) return route.fulfill({ json: { ...listing, offerings: [first, westOffering, second] } });
      return route.fulfill({ json: { items: state.suspended ? [] : [listing], next_cursor: null, date_enabled: false } });
    }
    if (id) return route.fulfill({ json: { id, name, offerings: id === doctorId ? [first, westOffering] : [second] } });
    const compare = query.get("compare");
    if (compare) {
      const items = (state.suspended ? [first] : [first, second]).filter((item) => compare.split(",").includes(item.id));
      return route.fulfill({ json: { items, omitted: compare.split(",").length - items.length, comparable: false } });
    }
    state.queries.push(new URLSearchParams(query));
    return route.fulfill({ json: { items: state.suspended ? [] : [first, second], next_cursor: null, date_enabled: false } });
  });
  return state;
}

export async function checkAccessibility(page: Page) {
  await page.addScriptTag({ content: axe.source });
  const violations = await page.evaluate(async () => {
    const { violations } = await window.axe.run({ runOnly: { type: "tag", values: [
      "wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa",
    ] } });
    return violations.map(({ id, nodes }) => `${id}: ${nodes.map(({ target }) => target.join(" ")).join("; ")}`);
  });
  expect(violations).toEqual([]);
}
