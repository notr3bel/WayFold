import AxeBuilder from "@axe-core/playwright";
import fs from "fs";
import path from "path";
import { expect, test } from "../fixtures/wayfold";
import { executeAndOpenWorkspace, planObjective } from "../helpers/workflow";

const SCREENSHOT_DIR = path.resolve(__dirname, "../../test-results/milestone6-screenshots");

test.describe("Milestone 6.1 Theme, Settings & Visual Hardening", () => {
  test("Scenario A & B: Theme persistence, System mode, Settings sections, density, and reset @smoke", async ({
    page,
    loginAs,
  }) => {
    fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });

    // Light & Dark login screenshots
    await page.goto("/login");
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "01-login-light.png") });
    await page.getByRole("button", { name: /appearance theme/i }).click();
    await page.getByRole("menuitemradio", { name: /^dark$/i }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "01-login-dark.png") });

    // Reset back to light before signing in
    await page.getByRole("button", { name: /appearance theme/i }).click();
    await page.getByRole("menuitemradio", { name: /^light$/i }).click();

    await loginAs("ADMIN");
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "02-overview-light.png") });

    // Switch to Dark via header control, navigate, reload, verify persistence
    await page.getByRole("button", { name: /appearance theme/i }).click();
    await page.getByRole("menuitemradio", { name: /^dark$/i }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "02-overview-dark.png") });

    await page.goto("/transactions");
    await expect(page.getByRole("heading", { name: "Transactions" })).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "03-transactions-dark.png") });

    await page.reload();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");

    // Emulate System dark/light
    await page.emulateMedia({ colorScheme: "light" });
    await page.getByRole("button", { name: /appearance theme/i }).click();
    await page.getByRole("menuitemradio", { name: /^system$/i }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
    await page.emulateMedia({ colorScheme: "dark" });
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");

    // Settings sections + density + reduced motion + reset
    await page.goto("/settings");
    await expect(page.getByRole("heading", { name: "Settings" })).toBeVisible();
    await page.getByRole("tab", { name: /appearance/i }).click();
    await page.getByRole("button", { name: /^compact$/i }).click();
    await page.getByRole("button", { name: /reduce motion/i }).click();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "09-settings-appearance-dark.png") });

    await page.reload();
    await expect(page.locator("html")).toHaveAttribute("data-density", "compact");
    await expect(page.locator("html")).toHaveAttribute("data-reduced-motion", "reduce");

    await page.getByRole("tab", { name: /appearance/i }).click();
    await page.getByRole("button", { name: /reset appearance preferences/i }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
    await expect(page.locator("html")).toHaveAttribute("data-density", "comfortable");

    await page.getByRole("tab", { name: /intelligence/i }).click();
    await expect(page.getByText(/read-only policy/i)).toBeVisible();

    await page.getByRole("tab", { name: /security & access/i }).click();
    await expect(page.getByText(/effective role permissions/i)).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "10-settings-security-light.png") });

    await page.getByRole("tab", { name: /about wayfold/i }).click();
    await expect(page.getByText(/spectov snh'26/i)).toBeVisible();
  });

  test("Scenario C, D & E: Theme switch during active execution, Dark mode charts, approval & CSV export", async ({
    page,
    loginAs,
  }) => {
    fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
    await loginAs("ADMIN");

    // Product comparison + theme switch during execution + dark mode charts
    await planObjective(page, "Compare the top three products by revenue over the last 30 days.");
    await page.getByRole("button", { name: /execute workflow/i }).click();
    await page.getByRole("button", { name: /appearance theme/i }).click();
    await page.getByRole("menuitemradio", { name: /^dark$/i }).click();
    await expect(page.getByRole("link", { name: /open adaptive workspace/i })).toBeVisible({
      timeout: 20_000,
    });
    await page.getByRole("link", { name: /open adaptive workspace/i }).click();
    await expect(page.getByText("Top Ranked Products")).toBeVisible();
    await expect(page.getByLabel("Product revenue comparison chart")).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "04-product-comparison-dark.png") });

    // Contextual Revenue Report -> Approve -> Execute -> Dark Mode CSV Download
    await page.getByRole("button", { name: /generate revenue report/i }).click();
    await expect(page.getByRole("button", { name: /approve plan/i })).toBeVisible({
      timeout: 20_000,
    });
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "07-approval-dark.png") });
    await page.getByRole("button", { name: /approve plan/i }).click();
    await executeAndOpenWorkspace(page);

    const dlPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: /download csv/i }).click();
    const dl = await dlPromise;
    const csvPath = await dl.path();
    expect(fs.readFileSync(csvPath!, "utf-8")).toContain("Reference,Occurred At (UTC)");

    // Audit Trail Dark screenshot
    await page.goto("/audit-trail");
    await expect(page.getByRole("heading", { name: "Audit Trail" })).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "08-audit-trail-dark.png") });
  });

  test("Scenario F & G: Restricted VIEWER settings & Dark mode responsive axe-core audit @smoke", async ({
    page,
    loginAs,
  }) => {
    fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
    await loginAs("VIEWER");

    await page.getByRole("button", { name: /appearance theme/i }).click();
    await page.getByRole("menuitemradio", { name: /^dark$/i }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");

    await page.goto("/settings");
    await page.getByRole("tab", { name: /security & access/i }).click();
    await expect(
      page.getByText(/report generation, approvals, and csv export are restricted/i)
    ).toBeVisible();

    for (const vp of [
      { width: 1440, height: 900 },
      { width: 768, height: 1024 },
      { width: 390, height: 844 },
    ]) {
      await page.setViewportSize(vp);
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth
      );
      expect(overflow, `Dark mode horizontal overflow at ${vp.width}x${vp.height}`).toBe(false);
    }

    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "11-settings-mobile-dark.png") });

    const axeResults = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag22aa"])
      .analyze();
    const seriousOrCritical = axeResults.violations.filter(
      (v) => v.impact === "serious" || v.impact === "critical"
    );
    expect(
      seriousOrCritical,
      `Dark mode a11y violations: ${JSON.stringify(seriousOrCritical.map((v) => v.id))}`
    ).toEqual([]);
  });
});
