import { test as base } from "@playwright/test";
export { expect } from "@playwright/test";

export const test = base.extend<{ offlineRoutes: void }>({
  offlineRoutes: [async ({ context, baseURL }, use) => {
    const unexpected: string[] = [];
    await context.route("**/*", async (route) => {
      const url = new URL(route.request().url());
      if (url.origin !== baseURL || /^\/(api|staff)\//.test(url.pathname)) {
        unexpected.push(url.pathname);
        return route.abort();
      }
      return route.continue();
    });
    await use();
    if (unexpected.length) throw new Error(`Unexpected gallery requests: ${unexpected.join(", ")}`);
  }, { auto: true }],
});
