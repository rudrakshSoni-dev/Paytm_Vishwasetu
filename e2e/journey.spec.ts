import { expect, test } from "@playwright/test";
import { holdToConfirm, onboard, signUp, uniqueEmail } from "./helpers";

test.describe.serial("student journey", () => {
  test("onboard → dashboard → document → payment → inbox", async ({ page }) => {
    await signUp(page, { name: "Asha Test", email: uniqueEmail("student"), segment: "student" });
    await onboard(page, "United Kingdom");

    // Dashboard shows deterministic numbers and the corridor.
    await expect(page.getByRole("heading", { name: /Asha\./ })).toBeVisible();
    await expect(page.getByText("Next up")).toBeVisible();
    await expect(page.getByText("Tuition instalment").first()).toBeVisible();
    await expect(page.getByText("GB-STUDENT-WORK")).toBeVisible();

    // Document intelligence: synthetic invoice → fields with provenance → confirm.
    await page.getByRole("link", { name: "Documents" }).first().click();
    await page.getByRole("button", { name: "Tuition invoice · London" }).click();
    await expect(page.getByText("Ready to review").first()).toBeVisible({ timeout: 60_000 });
    await expect(page.getByText("“Total tuition fee: £28,500.00”")).toBeVisible();
    await page.getByRole("button", { name: "Confirm and add to my plan" }).click();
    await expect(page.getByText("Added to your plan.")).toBeVisible();

    // Payment preparation is a transparent simulation with consent.
    await page.getByRole("link", { name: "Payments" }).first().click();
    await expect(page.getByText(/Simulation only\. No money moves\./)).toBeVisible();
    await page.getByRole("button", { name: "+ New payment" }).click();
    await page.getByRole("button", { name: "Get quote" }).click();
    await expect(page.getByText("Itemised quote")).toBeVisible();
    await expect(page.getByText("IN-GST-FX-CONVERSION").first()).toBeVisible();
    await page.getByRole("button", { name: /Run compliance checks/ }).click();
    await expect(page.getByText("Compliance checklist")).toBeVisible();
    await expect(page.getByText("LRS annual limit")).toBeVisible();
    await holdToConfirm(page, /Press and hold to consent/);
    await expect(page.getByText("Consent recorded").first()).toBeVisible();
    await page.getByRole("button", { name: /Submit to simulated partner/ }).click();
    await expect(page.getByText("Submitted (simulated)").first()).toBeVisible();

    // Reminders are generated from the plan.
    await page.getByRole("link", { name: "Inbox" }).first().click();
    await page.getByRole("button", { name: "Check now" }).click();
    await expect(page.getByText(/due/i).first()).toBeVisible();
  });
});

test("NRI onboarding shows residency and NRE/NRO guidance", async ({ page }) => {
  await signUp(page, { name: "Ravi Test", email: uniqueEmail("nri"), segment: "nri" });
  await page.getByRole("button", { name: /United Arab Emirates/ }).click();
  await page.getByRole("button", { name: /^Continue/ }).click();
  await page.getByLabel(/Days spent in India/).fill("96");
  await page.getByRole("switch", { name: /NRE/ }).click();
  for (let step = 2; step < 6; step++) await page.getByRole("button", { name: /^Continue/ }).click();
  await expect(page.getByText("Step 6 of 6")).toBeVisible();
  await page.getByRole("button", { name: /See my plan/ }).click();
  await expect(page.getByText("Residency days in India")).toBeVisible();
  await expect(page.getByText("NRE / NRO routing")).toBeVisible();
  await expect(page.getByText("Support for parents").first()).toBeVisible();
});

test("planner streams agents or reports a missing key honestly", async ({ page }) => {
  await signUp(page, { name: "Plan Test", email: uniqueEmail("planner"), segment: "student" });
  await (await import("./helpers")).onboard(page, "Canada");
  await page.getByRole("link", { name: "Planner" }).first().click();
  await page.getByRole("button", { name: /next tuition instalment/ }).click();
  // Either a verified answer arrives, or the API states plainly that no model key is configured.
  await expect(page.getByText(/Every number verified|deterministic summary|Gemini API key is not configured/)).toBeVisible({ timeout: 90_000 });
});
