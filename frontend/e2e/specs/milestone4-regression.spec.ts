import fs from "fs";
import { expect, test } from "../fixtures/wayfold";
import { executeAndOpenWorkspace, planObjective } from "../helpers/workflow";

test.describe("Milestone 4 React Runtime Regression", () => {
  test("transitions Product Comparison -> Generate Revenue Report -> Download -> Restore without Hook errors @smoke", async ({
    page,
    loginAs,
  }) => {
    await loginAs("ADMIN");

    // 1-6: Plan, execute, and open Product Comparison adaptive workspace
    await planObjective(
      page,
      "Compare the top three products by revenue over the last 30 days"
    );
    await executeAndOpenWorkspace(page);
    const productWsUrl = page.url();

    // 7: Verify ranked products, chart, and comparative metrics
    await expect(page.getByText("Top Ranked Products")).toBeVisible();
    await expect(page.getByText("Wayfold Enterprise Suite").first()).toBeVisible();
    await expect(page.getByLabel("Product revenue comparison chart")).toBeVisible();
    await expect(page.getByText("Product Comparative Metrics")).toBeVisible();

    // 8: Select contextual Generate Revenue Report action
    await page.getByRole("button", { name: /generate revenue report/i }).click();

    // 9-11: Approve, execute, and open Revenue Report adaptive workspace
    await page.getByRole("button", { name: /approve plan/i }).click();
    await expect(page.getByRole("button", { name: /execute workflow/i })).toBeEnabled();
    await executeAndOpenWorkspace(page);
    const reportWsUrl = page.url();
    expect(reportWsUrl).not.toBe(productWsUrl);

    // 12-14: Verify report summary, download CSV, and validate CSV contents
    await expect(page.getByText(/Revenue Summary \(/i).first()).toBeVisible();
    const downloadPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: /download csv/i }).click();
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toMatch(/wayfold-report-export\.csv$/i);
    const csvPath = await download.path();
    expect(csvPath).toBeTruthy();
    const csvContent = fs.readFileSync(csvPath!, "utf-8");
    expect(csvContent).toContain("Reference,Occurred At (UTC)");

    // 15-19: Navigate back to product comparison, reopen report workspace, refresh, and verify persistence
    await page.goto(productWsUrl);
    await expect(page.getByText("Top Ranked Products")).toBeVisible();

    await page.goto(reportWsUrl);
    await expect(page.getByRole("button", { name: /download csv/i })).toBeVisible();

    await page.reload();
    await expect(page.getByRole("button", { name: /download csv/i })).toBeVisible();
    await expect(page.getByText("Verified").first()).toBeVisible();
  });
});
