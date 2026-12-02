import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "../fixtures/wayfold";
import { executeAndOpenWorkspace, planObjective } from "../helpers/workflow";

const VIEWPORTS = [
  { name: "desktop", width: 1440, height: 900 },
  { name: "tablet", width: 768, height: 1024 },
  { name: "mobile", width: 390, height: 844 },
] as const;

test.describe("Responsive Layout & Accessibility", () => {
  test("verifies no horizontal overflow across desktop, tablet, and mobile viewports @smoke", async ({
    page,
    loginAs,
  }) => {
    await loginAs("ADMIN");
    await planObjective(page, "Compare the top three products by revenue over the last 30 days");
    await executeAndOpenWorkspace(page);

    for (const vp of VIEWPORTS) {
      await page.setViewportSize({ width: vp.width, height: vp.height });
      await expect(page.getByText("Top Ranked Products")).toBeVisible();

      const overflow = await page.evaluate(() => {
        return document.documentElement.scrollWidth > window.innerWidth;
      });
      expect(overflow, `Horizontal overflow detected on ${vp.name} (${vp.width}x${vp.height})`).toBe(
        false
      );
    }
  });

  test("runs axe-core accessibility scan on Overview and Adaptive Workspace @smoke", async ({
    page,
    loginAs,
  }) => {
    await loginAs("ADMIN");

    const overviewScan = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa"])
      .analyze();
    const overviewSerious = overviewScan.violations.filter(
      (v) => v.impact === "critical" || v.impact === "serious"
    );
    expect(
      overviewSerious,
      `Overview a11y violations: ${JSON.stringify(overviewSerious.map((v) => v.id))}`
    ).toEqual([]);

    await planObjective(
      page,
      "Investigate failed transactions over the last seven days, identify the likely cause and show affected customers"
    );
    await executeAndOpenWorkspace(page);
    await expect(page.getByText("Failure Investigation Findings")).toBeVisible();
    // Allow 200ms motion fade-in to settle before measuring WCAG contrast
    await page.waitForTimeout(300);

    const wsScan = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa"])
      .analyze();
    const wsSerious = wsScan.violations.filter(
      (v) => v.impact === "critical" || v.impact === "serious"
    );
    expect(
      wsSerious,
      `Workspace a11y violations: ${JSON.stringify(wsSerious.map((v) => v.id))}`
    ).toEqual([]);
  });
});
