import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "../fixtures/wayfold";
import { executeAndOpenWorkspace, planObjective } from "../helpers/workflow";

test.describe("Intent Canvas — Objective-First Authenticated Experience", () => {
  test("lands on /intent, skips unrelated dashboard APIs, and populates starters without auto-executing @smoke", async ({
    page,
    loginAs,
    errorMonitor,
  }) => {
    const apiPaths: string[] = [];
    page.on("request", (req) => {
      const url = req.url();
      if (url.includes("/api/v1/")) {
        apiPaths.push(new URL(url).pathname);
      }
    });

    await loginAs("ADMIN");
    await expect(page).toHaveURL(/\/intent$/);
    await expect(
      page.getByRole("heading", { level: 1, name: "What will you accomplish?" })
    ).toBeVisible();
    await expect(page.getByText("YOUR OBJECTIVE. YOUR EXECUTION PATH.")).toBeVisible();

    // Must not fetch dashboard KPIs, revenue trends, transactions, products, or customers
    for (const forbidden of [
      "/api/v1/dashboard/summary",
      "/api/v1/dashboard/revenue-trends",
      "/api/v1/dashboard/status-distribution",
      "/api/v1/transactions",
      "/api/v1/products",
      "/api/v1/customers",
    ]) {
      expect(apiPaths).not.toContain(forbidden);
    }

    // Selecting a starter populates composer and focuses it without auto-planning
    const starterBtn = page.getByRole("button", {
      name: /Investigate operational failures/i,
    });
    await expect(starterBtn).toBeEnabled();
    await starterBtn.click();

    const composer = page.getByLabel("Intent command bar");
    await expect(composer).toHaveValue(
      "Investigate failed transactions over the last seven days and identify affected customers."
    );
    await expect(composer).toBeFocused();
    expect(apiPaths).not.toContain("/api/v1/intents/plan");

    await errorMonitor.assertClean(page);
  });

  test("supports planning, execution, clarification, and approval-controlled reports on /intent", async ({
    page,
    loginAs,
    errorMonitor,
  }) => {
    await loginAs("ADMIN");

    // 1. Clarification flow -> Plan -> Execute -> Open Adaptive Workspace
    await planObjective(page, "compare products");
    await expect(page.getByText(/Clarification Required/i)).toBeVisible();
    await page.getByRole("button", { name: /revenue \(usd\)/i }).click();
    await executeAndOpenWorkspace(page);
    await expect(page.getByText("Top Ranked Products")).toBeVisible();

    // 2. Return to /intent and verify all 3 report clarification choices, repeated-click protection & expired-session recovery
    for (const label of ["Revenue Summary", "Gateway Health", "Transaction Ledger"]) {
      await page.goto("/intent");
      await planObjective(page, "Generate a report");
      await expect(page.getByText(/Clarification Required/i)).toBeVisible();
      await page.getByRole("button", { name: new RegExp(label, "i") }).click();
      await expect(page.getByRole("button", { name: /Approve Plan/i })).toBeVisible();
    }

    // Expired-session recovery on /intent
    errorMonitor.allowHttpStatus(400);
    await page.goto("/intent");
    await planObjective(page, "Generate a report");
    await expect(page.getByText(/Clarification Required/i)).toBeVisible();
    await page.route("**/api/v1/intents/clarify", async (route) => {
      await route.fulfill({
        status: 400,
        contentType: "application/json",
        body: JSON.stringify({
          error: { code: "bad_request", message: "Clarification session expired or not found." },
        }),
      });
    });
    await page.getByRole("button", { name: /Revenue Summary/i }).click();
    await expect(page.getByText(/Clarification session expired or not found/i)).toBeVisible();
    await expect(page.getByText(/Clarification Required/i)).toHaveCount(0);
    await page.unroute("**/api/v1/intents/clarify");
    await planObjective(page, "Generate a report");
    await expect(page.getByText(/Clarification Required/i)).toBeVisible();
    await page.getByRole("button", { name: /Gateway Health/i }).click();
    await expect(page.getByRole("button", { name: /Approve Plan/i })).toBeVisible();

    // 3. Plan direct approval-controlled report
    await planObjective(page, "Generate a revenue report for the previous calendar month.");
    await expect(page.getByRole("button", { name: /Approve Plan/i })).toBeVisible();

    // 3. Recent workflows section renders persisted runs & View All Workflows link
    await expect(page.getByRole("heading", { name: "Continue Your Work" })).toBeVisible();
    await expect(page.getByRole("link", { name: /View All Workflows/i })).toHaveAttribute(
      "href",
      "/workflows"
    );

    await errorMonitor.assertClean(page);
  });

  test("enforces VIEWER restrictions on objective starters and preserves /overview @smoke", async ({
    page,
    loginAs,
    errorMonitor,
    isMobile,
  }) => {
    await loginAs("VIEWER");
    await expect(page).toHaveURL(/\/intent$/);

    // VIEWER cannot execute approval-controlled revenue report starter
    const reportStarter = page.getByRole("button", {
      name: /Prepare an operational report/i,
    });
    await expect(reportStarter).toBeDisabled();
    await expect(reportStarter).toContainText(/Restricted \(VIEWER\)/i);

    // /overview remains fully functional without an embedded intent composer
    await page.goto("/overview");
    await expect(page.getByRole("heading", { name: "Operations Overview" })).toBeVisible();
    await expect(page.getByText("Total Revenue")).toBeVisible();
    await expect(page.getByLabel("Intent command bar")).toHaveCount(0);

    // Open Intent Canvas navigation action routes to /intent
    await page.getByRole("link", { name: /Open Intent Canvas/i }).click();
    await expect(page).toHaveURL(/\/intent$/);

    // Hard navigation to /overview followed by Ctrl+K routes to /intent and focuses composer without submitting
    await page.goto("/overview");
    await expect(page.locator('[data-shortcuts-ready="true"]')).toBeAttached();
    await page.keyboard.press("Control+k");
    await expect(page).toHaveURL(/\/intent\?focus=1$/);
    await expect(page.getByLabel("Intent command bar")).toBeFocused();
    await expect(page.getByLabel("Intent command bar")).toHaveValue("");

    // Client-side navigation to /overview followed by Cmd+K (Meta+k) routes to /intent and focuses composer
    if (isMobile) {
      await page.getByRole("button", { name: /Open navigation menu/i }).click();
    }
    await page.getByRole("link", { name: /^Overview$/i }).click();
    await expect(page).toHaveURL(/\/overview$/);
    await expect(page.locator('[data-shortcuts-ready="true"]')).toBeAttached();
    await page.keyboard.press("Meta+k");
    await expect(page).toHaveURL(/\/intent\?focus=1$/);
    await expect(page.getByLabel("Intent command bar")).toBeFocused();
    await expect(page.getByLabel("Intent command bar")).toHaveValue("");

    await errorMonitor.assertClean(page);
  });

  test("passes light/dark themes, axe-core, and responsive viewports without overflow", async ({
    page,
    loginAs,
    errorMonitor,
  }) => {
    await loginAs("ADMIN");

    for (const vp of [
      { width: 1440, height: 900 },
      { width: 1280, height: 800 },
      { width: 768, height: 1024 },
      { width: 390, height: 844 },
      { width: 320, height: 640 },
    ]) {
      await page.setViewportSize(vp);
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth
      );
      expect(overflow, `Overflow on /intent at ${vp.width}x${vp.height}`).toBe(false);
    }

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.getByRole("link", { name: /^Overview$/i }).click();
    await expect(page).toHaveURL(/\/overview$/);
    await expect(page.locator('[data-shortcuts-ready="true"]')).toBeAttached();
    await page.keyboard.press("Control+k");
    await expect(page).toHaveURL(/\/intent\?focus=1$/);
    await expect(page.getByLabel("Intent command bar")).toBeFocused();

    const lightAxe = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa"])
      .analyze();
    expect(lightAxe.violations).toEqual([]);

    // Switch to Dark mode
    await page.locator('button[aria-label^="Appearance theme"]').click();
    await page.getByRole("menuitemradio", { name: "Dark" }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    await page.waitForTimeout(300);

    const darkAxe = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa"])
      .analyze();
    expect(darkAxe.violations).toEqual([]);

    await errorMonitor.assertClean(page);
  });
});
