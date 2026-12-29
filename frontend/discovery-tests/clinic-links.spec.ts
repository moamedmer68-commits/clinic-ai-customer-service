import { expect, test } from "@playwright/test";
import jsQR from "jsqr";
import { checkAccessibility, fixtureDirectory } from "./fixtures";

test("printable clinic link is canonical and suspension clears its public details", async ({ page }, info) => {
  const fixture = await fixtureDirectory(page);
  await page.goto("/clinics/jasmine-practice?lang=en-EG&return=opaque-test-only");
  await expect(page.getByRole("heading", { name: "Jasmine Medical Practice" })).toBeVisible();
  const code = page.getByRole("img", { name: "Clinic page QR code" });
  await expect(code).toBeVisible();
  const address = page.getByRole("link", { name: /127.0.0.1.*jasmine-practice/ });
  const canonical = await address.getAttribute("href");
  expect(canonical).toMatch(/\/clinics\/jasmine-practice$/);
  const image = await code.evaluate((element: HTMLImageElement) => {
    const canvas = document.createElement("canvas");
    canvas.width = element.naturalWidth;
    canvas.height = element.naturalHeight;
    const context = canvas.getContext("2d")!;
    context.drawImage(element, 0, 0);
    return { width: canvas.width, height: canvas.height, bytes: Array.from(context.getImageData(0, 0, canvas.width, canvas.height).data) };
  });
  const scanned = jsQR(new Uint8ClampedArray(image.bytes), image.width, image.height);
  expect(scanned?.data).toBe(canonical);
  await page.emulateMedia({ media: "print" });
  await expect(page.getByRole("button", { name: "Print clinic code" })).toBeHidden();
  await expect(code).toBeVisible();
  await page.emulateMedia({ media: "screen" });
  await checkAccessibility(page);
  await page.screenshot({ path: info.outputPath("clinic-en-EG-1280.png"), fullPage: true });
  fixture.suspended = true;
  await page.setViewportSize({ width: 360, height: 820 });
  await page.goto(scanned!.data + "?lang=ar-EG");
  await expect(page.getByText("صفحة العيادة مش متاحة")).toBeVisible();
  await expect(page.getByText("عيادة الياسمين")).toHaveCount(0);
  await expect(page.getByRole("main").getByRole("link", { name: "ابحث عن دكتور", exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: /احجز|Book/i })).toHaveCount(0);
  await checkAccessibility(page);
  await page.screenshot({ path: info.outputPath("clinic-unavailable-ar-EG-360.png"), fullPage: true });
});
