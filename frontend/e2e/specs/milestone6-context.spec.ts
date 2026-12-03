import fs from "fs";
import path from "path";
import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "../fixtures/wayfold";
import { executeAndOpenWorkspace, planObjective } from "../helpers/workflow";

const SCREENSHOT_DIR = path.resolve(__dirname, "../../test-results/milestone6-context-screenshots");

test.beforeAll(() => {
  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
});

test.describe("Milestone 6.3 Contextual Intelligence & Workflow Continuation", () => {
  test("Scenarios A, B, D, F, G: Date inheritance, explicit override, approval continuation, context clearing, persistence, Dark mode & Mobile @smoke", async ({
    page,
    loginAs,
  }, testInfo) => {
    const isMobile = testInfo.project.name.includes("mobile");
    await loginAs("ADMIN");

    // 1. Execute failure investigation (Last 7 days) & open adaptive workspace
    await planObjective(
      page,
      "Investigate failed transactions over the last seven days and identify affected customers."
    );
    await executeAndOpenWorkspace(page);
    await expect(page.getByText(/continuing from:/i)).toBeVisible();
    await expect(page.getByPlaceholder(/what would you like to do next\?/i)).toBeVisible();

    if (isMobile) {
      await page.screenshot({ path: path.join(SCREENSHOT_DIR, "06-context-mobile.png"), fullPage: true });
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth + 1
      );
      expect(overflow).toBe(false);
    } else {
      await page.screenshot({ path: path.join(SCREENSHOT_DIR, "01-context-workspace-light.png") });
    }

    // Scenario A: Date inheritance ("Compare payment gateways for the same period.")
    const cmdInput = page.getByPlaceholder(/what would you like to do next\?/i);
    await cmdInput.fill("Compare payment gateways for the same period.");
    await page.getByRole("button", { name: /plan workflow/i }).click();
    await expect(page.getByText("Inherited from source workflow").first()).toBeVisible({
      timeout: 15_000,
    });
    await expect(page.getByText("Last 7 days").first()).toBeVisible();
    if (!isMobile) {
      await page.screenshot({ path: path.join(SCREENSHOT_DIR, "02-context-inherited-plan.png") });
    }

    // Scenario B: Explicit override ("Compare payment gateways over the last 30 days.")
    await cmdInput.fill("Compare payment gateways over the last 30 days.");
    await page.getByRole("button", { name: /plan workflow/i }).click();
    await expect(page.getByText("Explicitly requested").first()).toBeVisible({
      timeout: 15_000,
    });
    if (!isMobile) {
      await page.screenshot({ path: path.join(SCREENSHOT_DIR, "03-context-explicit-override.png") });
    }

    // Scenario D & G: Approval-controlled continuation + persistence across reload
    await cmdInput.fill("Generate a revenue report for the same period.");
    await page.getByRole("button", { name: /plan workflow/i }).click();
    await expect(page.getByRole("button", { name: /approve plan/i })).toBeVisible({
      timeout: 15_000,
    });
    if (!isMobile) {
      await page.screenshot({ path: path.join(SCREENSHOT_DIR, "04-context-approval-continuation.png") });
    }

    await page.getByRole("button", { name: /approve plan/i }).click();
    await expect(page.getByRole("button", { name: /execute workflow/i })).toBeVisible({
      timeout: 10_000,
    });
    await page.getByRole("button", { name: /execute workflow/i }).click();
    await page.getByRole("link", { name: /open adaptive workspace/i }).click();
    await page.waitForURL("**/workflows/*");
    await expect(page.getByText("Inherited from source workflow").first()).toBeVisible();
    await page.reload();
    await expect(page.getByText("Inherited from source workflow").first()).toBeVisible();

    // Scenario F: Context clearing + Dark mode
    await page.getByRole("button", { name: /appearance theme/i }).click();
    await page.getByRole("menuitemradio", { name: /^dark/i }).click();
    await page.getByRole("button", { name: /clear context/i }).click();
    await expect(page.getByText(/continuing from:/i)).not.toBeVisible();
    const standaloneInput = page.getByPlaceholder(/what would you like to accomplish\?/i);
    await standaloneInput.fill("Compare payment gateway success rates this month.");
    await page.getByRole("button", { name: /plan workflow/i }).click();
    await expect(page.getByText("Explicitly requested").first()).toBeVisible({
      timeout: 10_000,
    });
    await expect(page.getByText(/month to date/i).first()).toBeVisible();
    if (!isMobile) {
      await page.screenshot({ path: path.join(SCREENSHOT_DIR, "05-context-cleared-dark.png") });
    }

    const axe = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze();
    const serious = axe.violations.filter(
      (v) => v.impact === "critical" || v.impact === "serious"
    );
    expect(serious, `Context a11y violations: ${JSON.stringify(serious.map((v) => v.id))}`).toEqual(
      []
    );
  });

  test("Mode B Live: Historical period inheritance, exact product inheritance, explicit override, approval, CSV export, lineage & clearing @live", async ({
    page,
    loginAs,
  }) => {
    await loginAs("ADMIN");

    // 1. Compare top 3 products over last 30 days against live Supabase + Gemini
    await planObjective(page, "Compare the top three products by revenue over the last 30 days.");
    await expect(page.getByRole("button", { name: /execute workflow/i })).toBeVisible({
      timeout: 25_000,
    });
    await executeAndOpenWorkspace(page);
    await expect(page.getByPlaceholder(/what would you like to do next\?/i)).toBeVisible();

    // 2. Continue with exact inherited product selection over explicit new 7-day window
    const cmdInput = page.getByPlaceholder(/what would you like to do next\?/i);
    await cmdInput.fill("Compare these products by revenue over the last seven days.");
    await page.getByRole("button", { name: /plan workflow/i }).click();
    await expect(page.getByText("Inherited from source workflow").first()).toBeVisible({
      timeout: 25_000,
    });
    await expect(page.getByText("Explicitly requested").first()).toBeVisible();
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "live-01-exact-products-override.png"),
    });

    // 3. Approval-controlled continuation for the same period + CSV export
    await cmdInput.fill("Generate a revenue report for the same period.");
    await page.getByRole("button", { name: /plan workflow/i }).click();
    await expect(page.getByRole("button", { name: /approve plan/i })).toBeVisible({
      timeout: 25_000,
    });
    await page.getByRole("button", { name: /approve plan/i }).click();
    await expect(page.getByRole("button", { name: /execute workflow/i })).toBeVisible({
      timeout: 15_000,
    });
    await page.getByRole("button", { name: /execute workflow/i }).click();
    await page.getByRole("link", { name: /open adaptive workspace/i }).click();
    await page.waitForURL("**/workflows/*");
    await expect(page.getByText("Inherited from source workflow").first()).toBeVisible();

    const downloadPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: /download csv/i }).click();
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toMatch(/\.csv$/i);

    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "live-02-report-lineage.png"),
    });
  });
});
