import { expect, test } from "@playwright/test";

async function noHorizontalScroll(page: import("@playwright/test").Page) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);
}

test("landing fits a phone", async ({ page }) => {
  await page.goto("/en");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await noHorizontalScroll(page);
  await page.screenshot({ path: "e2e/test-results/mobile-landing.png" });
  for (const id of ["journeys", "intelligence", "forex", "trust"]) {
    await page.locator(`#${id}`).scrollIntoViewIfNeeded();
    await noHorizontalScroll(page);
  }
  await page.locator("#forex").screenshot({ path: "e2e/test-results/mobile-forex.png" });
});

test("sign-up fits a phone", async ({ page }) => {
  await page.goto("/en/sign-up");
  await noHorizontalScroll(page);
  await page.screenshot({ path: "e2e/test-results/mobile-signup.png" });
});

test("landing has no console errors", async ({ page }) => {
  const errors: string[] = [];
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/en", { waitUntil: "networkidle" });
  await page.waitForTimeout(2500);
  await page.screenshot({ path: "e2e/test-results/mobile-landing.png" });
  expect(errors, errors.join("\n")).toEqual([]);
});
