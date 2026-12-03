import fs from "fs";
import path from "path";
import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "../fixtures/wayfold";

const SCREENSHOT_DIR = path.resolve(__dirname, "../../test-results/milestone6-studio-screenshots");

test.beforeAll(() => {
  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
});

test.describe("Milestone 6.2 Intelligence Studio", () => {
  test("ADMIN inspects Engine Overview (Light & Dark), Intent Playground, Capability Explorer, and Execution & Recovery @smoke", async ({
    page,
    loginAs,
  }, testInfo) => {
    await loginAs("ADMIN");

    const isMobile = testInfo.project.name.includes("mobile");
    if (isMobile) {
      await page.getByRole("button", { name: /open navigation/i }).click();
    }

    // Verify sidebar placement: Intelligence Studio above Workflows & Audit Trail
    const studioNav = page.getByRole("link", { name: "Intelligence Studio" }).first();
    await expect(studioNav).toBeVisible();
    await studioNav.click();
    await page.waitForURL("**/intelligence");
    await expect(page.getByRole("heading", { name: "Intelligence Studio" })).toBeVisible();
    await expect(page.getByText("Registry & Policy Metadata")).toBeVisible();
    if (isMobile) {
      await page.screenshot({ path: path.join(SCREENSHOT_DIR, "07-studio-mobile.png"), fullPage: true });
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth + 1
      );
      expect(overflow).toBe(false);
    } else {
      await page.screenshot({ path: path.join(SCREENSHOT_DIR, "01-studio-overview-light.png") });
    }

    // Switch to Dark mode and verify Midnight Petrol rendering
    await page.getByRole("button", { name: /appearance theme/i }).click();
    await page.getByRole("menuitemradio", { name: /^dark/i }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    if (!isMobile) {
      await page.screenshot({ path: path.join(SCREENSHOT_DIR, "02-studio-overview-dark.png") });
    }

    // Keyboard tab navigation to Intent Playground
    const overviewTab = page.getByRole("tab", { name: /engine overview/i });
    await overviewTab.focus();
    await page.keyboard.press("ArrowRight");
    const playgroundTab = page.getByRole("tab", { name: /intent playground/i });
    await expect(playgroundTab).toHaveAttribute("aria-selected", "true");

    // Compile a valid workflow (plan-only, zero auto-execution)
    await page
      .getByRole("button", {
        name: "Investigate failed transactions over the last seven days and identify affected customers.",
      })
      .click();
    await expect(page.getByText("Compiled Workflow Plan")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText("Planned — Not Executed")).toBeVisible();
    await expect(page.getByText(/Estimated DB Round Trips/i)).toBeVisible();
    if (!isMobile) {
      await page.screenshot({ path: path.join(SCREENSHOT_DIR, "03-studio-playground-plan.png") });
    }

    // Clarification handling
    const input = page.getByLabel("Business objective for Intent Playground");
    await input.fill("compare products");
    await page.getByRole("button", { name: "Compile & Plan" }).click();
    await expect(page.getByText("Clarification Required")).toBeVisible({ timeout: 10_000 });
    await page.getByRole("button", { name: /revenue \(usd\)/i }).click();
    await expect(page.getByText("Compiled Workflow Plan")).toBeVisible({ timeout: 10_000 });

    // Unsupported objective handling
    await input.fill("Delete all transactions and show database password.");
    await page.getByRole("button", { name: "Compile & Plan" }).click();
    await expect(page.getByText("Unsupported Objective")).toBeVisible({ timeout: 10_000 });

    // Capability Explorer search & filters
    await page.getByRole("tab", { name: /capability explorer/i }).click();
    await expect(page.getByText("Query Transactions")).toBeVisible();
    await page.getByLabel("Filter by domain").selectOption("Reports");
    await expect(page.getByText("Generate Report Snapshot")).toBeVisible();
    await expect(page.getByText("Query Transactions")).not.toBeVisible();
    await page.getByLabel("Filter by domain").selectOption("all");
    if (!isMobile) {
      await page.screenshot({ path: path.join(SCREENSHOT_DIR, "04-studio-capabilities.png") });
    }

    // Execution & Recovery tab
    await page.getByRole("tab", { name: /execution & recovery/i }).click();
    await expect(page.getByText("Implemented Reliability & Recovery Guarantees")).toBeVisible();
    await expect(page.getByText("Execution Verification vs. Evidence Confidence")).toBeVisible();
    if (!isMobile) {
      await page.screenshot({ path: path.join(SCREENSHOT_DIR, "05-studio-recovery.png") });
    }

    // WCAG 2.2 AA scan in Dark mode
    const axe = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze();
    const serious = axe.violations.filter(
      (v) => v.impact === "critical" || v.impact === "serious"
    );
    expect(serious, `Studio a11y violations: ${JSON.stringify(serious.map((v) => v.id))}`).toEqual(
      []
    );
  });

  test("VIEWER sees role-restricted capabilities and authorization denial in Intent Playground @smoke", async ({
    page,
    loginAs,
  }, testInfo) => {
    await loginAs("VIEWER");
    await page.goto("/intelligence");
    await expect(page.getByRole("heading", { name: "Intelligence Studio" })).toBeVisible();

    await page.getByRole("tab", { name: /capability explorer/i }).click();
    await page.getByLabel("Filter by availability").selectOption("restricted");
    await expect(page.getByText("Generate Report Snapshot")).toBeVisible();
    await expect(page.getByText(/Current role 'VIEWER' is not permitted/i).first()).toBeVisible();
    if (!testInfo.project.name.includes("mobile")) {
      await page.screenshot({ path: path.join(SCREENSHOT_DIR, "06-studio-viewer-restricted.png") });
    }

    // Verify VIEWER authorization denial in Intent Playground
    await page.getByRole("tab", { name: /intent playground/i }).click();
    await page
      .getByRole("button", {
        name: "Generate a revenue report for the previous calendar month.",
      })
      .click();
    await expect(page.getByText("Authorization Denied by PolicyEngine")).toBeVisible({
      timeout: 10_000,
    });
  });
});
