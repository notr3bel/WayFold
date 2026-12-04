import type { Page } from "@playwright/test";
import { expect, test } from "../fixtures/wayfold";

async function navigateViaSidebar(page: Page, href: string) {
  const desktopLink = page.locator(`nav a[href="${href}"]`).first();
  if (await desktopLink.isVisible()) {
    await desktopLink.click();
    return;
  }
  await page.getByRole("button", { name: /open navigation/i }).click();
  await page.locator(`nav a[href="${href}"]`).last().click();
}

test.describe("Frontend Query Caching, Pagination & Reports Readiness", () => {
  test("reuses fresh cached queries across navigation, keeps rows during pagination, and renders Reports @smoke", async ({
    page,
    loginAs,
  }) => {
    await loginAs("ADMIN");

    let txCalls = 0;
    let productCalls = 0;
    let impactCalls = 0;
    page.on("request", (req) => {
      const url = req.url();
      if (url.includes("/api/v1/transactions?")) txCalls += 1;
      if (url.includes("/api/v1/products?")) productCalls += 1;
      if (url.includes("/api/v1/intents/impact-evidence")) impactCalls += 1;
    });

    // Visit Products -> Transactions -> Impact Lab -> Reports
    await navigateViaSidebar(page, "/products");
    await expect(page).toHaveURL(/\/products$/);
    await expect(page.locator("table tbody tr").first()).toBeVisible();
    expect(productCalls).toBe(1);

    await navigateViaSidebar(page, "/transactions");
    await expect(page).toHaveURL(/\/transactions$/);
    await expect(page.locator("table tbody tr").first()).toBeVisible();
    expect(txCalls).toBe(1);

    // Same-scope pagination when >1 page exists; otherwise verify filter-change triggers fresh fetch
    const nextBtn = page.getByRole("button", { name: "Next page" });
    if (await nextBtn.isEnabled()) {
      await nextBtn.click();
      await expect(page.getByText(/Page 2 of/i)).toBeVisible();
      expect(txCalls).toBe(2);
    } else {
      await page.locator('select[aria-label="Filter by status"]').selectOption("failed");
      await expect(page.locator("table tbody tr").first()).toBeVisible();
      expect(txCalls).toBe(2);
    }

    // Revisit Products within 120s staleTime -> 0 additional API requests
    await navigateViaSidebar(page, "/products");
    await expect(page).toHaveURL(/\/products$/);
    await expect(page.locator("table tbody tr").first()).toBeVisible();
    expect(productCalls).toBe(1);

    // Impact Lab initial visit + revisit within 600s staleTime -> 1 API call total
    await navigateViaSidebar(page, "/impact-lab");
    await expect(page).toHaveURL(/\/impact-lab$/);
    await expect(page.getByText(/Interaction Reduction/i).first()).toBeVisible();
    await navigateViaSidebar(page, "/products");
    await navigateViaSidebar(page, "/impact-lab");
    await expect(page.getByText(/Interaction Reduction/i).first()).toBeVisible();
    expect(impactCalls).toBe(1);

    // Reports page data readiness with accurate heading & breakdown table
    await navigateViaSidebar(page, "/reports");
    await expect(page).toHaveURL(/\/reports$/);
    await expect(page.getByRole("heading", { name: "Reports & Analytics" })).toBeVisible();
    await expect(page.getByText("Gateway Performance Breakdown")).toBeVisible();
    await expect(page.locator("table tbody tr").first()).toBeVisible();
  });
});
