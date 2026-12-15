import { expect, test } from "@playwright/test";

test.describe("landing", () => {
  test("tells the story and exposes live corridors", async ({ page }) => {
    await page.goto("/en");
    await expect(page.getByRole("heading", { level: 1 })).toContainText("Your world.");
    await expect(page.locator("canvas").first()).toBeVisible();

    // Clicking a city opens its corridor with a labelled simulated rate.
    await page.getByRole("button", { name: /Dubai/ }).first().getByText("Dubai", { exact: true }).click();
    const panel = page.getByRole("complementary", { name: /Dubai/ });
    await expect(panel).toBeVisible();
    await expect(panel.getByText("Simulated rate")).toBeVisible();
    await expect(panel.getByText(/₹\d+\.\d{2}/)).toBeVisible();

    // The simulator computes from the API, never placeholder numbers.
    await page.locator("#forex").scrollIntoViewIfNeeded();
    await expect(page.locator("#forex").getByText(/₹[\d.]+L/).first()).toBeVisible();
  });

  test("has no console errors", async ({ page }) => {
    const errors: string[] = [];
    page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto("/en", { waitUntil: "networkidle" });
    for (const id of ["journeys", "intelligence", "forex", "trust"]) await page.locator(`#${id}`).scrollIntoViewIfNeeded();
    await page.waitForTimeout(1500);
    expect(errors, errors.join("\n")).toEqual([]);
  });

  test("switches to Hindi", async ({ page }) => {
    await page.goto("/en");
    await page.getByRole("button", { name: "हि" }).first().click();
    await expect(page).toHaveURL(/\/hi$/);
    await expect(page.getByRole("heading", { level: 1 })).toContainText("आपकी दुनिया");
  });

  test("protects the workspace", async ({ page }) => {
    await page.goto("/en/app");
    await expect(page).toHaveURL(/\/en\/sign-in\?next=%2Fen%2Fapp/);
  });
});
