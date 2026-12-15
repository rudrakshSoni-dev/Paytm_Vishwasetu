import { expect, type Page } from "@playwright/test";

export const uniqueEmail = (tag: string) => `e2e.${tag}.${Date.now()}@vishwasetu.test`;
// Throwaway credential for accounts created by the suite against a local/staging stack only.
export const TEST_PASSWORD = "E2e-setu-pass-2026";

export async function signUp(page: Page, opts: { name: string; email: string; segment: "student" | "nri" }) {
  await page.goto(`/en/sign-up?segment=${opts.segment}`);
  await page.getByLabel("Full name").fill(opts.name);
  await page.getByLabel("Email").fill(opts.email);
  await page.getByLabel("Password").fill(TEST_PASSWORD);
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/en\/onboarding/);
}

export async function next(page: Page) {
  await page.getByRole("button", { name: /^Continue/ }).click();
}

/** Completes onboarding with the pre-filled corridor templates. */
export async function onboard(page: Page, country: string) {
  await page.getByRole("button", { name: new RegExp(country) }).first().click();
  await next(page);
  await expect(page.getByText("Step 2 of 6")).toBeVisible();
  await next(page);
  await expect(page.getByText("Step 3 of 6")).toBeVisible();
  await page.getByLabel(/Savings available today/).fill("8000");
  await next(page);
  await expect(page.getByText("Step 4 of 6")).toBeVisible();
  await next(page);
  await expect(page.getByText("Step 5 of 6")).toBeVisible();
  await next(page);
  await expect(page.getByText("Step 6 of 6")).toBeVisible();
  await expect(page.getByText("Monthly obligations")).toBeVisible();
  await page.getByRole("button", { name: /See my plan/ }).click();
  await expect(page).toHaveURL(/\/en\/app$/);
}

/** Press-and-hold consent: hold the pointer down longer than the confirm duration. */
export async function holdToConfirm(page: Page, name: RegExp) {
  const button = page.getByRole("button", { name });
  await button.scrollIntoViewIfNeeded();
  const box = (await button.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.waitForTimeout(1800);
  await page.mouse.up();
}
