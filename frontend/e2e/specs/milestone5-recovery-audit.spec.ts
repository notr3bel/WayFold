import { expect, test } from "../fixtures/wayfold";
import { executeAndOpenWorkspace, planObjective } from "../helpers/workflow";

test.describe("Milestone 5 Audit Trail, Insights & Recovery UI", () => {
  test("displays Audit Trail overview, filtering, event details, and Performance Insights @smoke", async ({
    page,
    loginAs,
  }) => {
    await loginAs("ADMIN");
    await planObjective(
      page,
      "Investigate failed transactions over the last seven days, identify the likely cause and show affected customers."
    );
    await executeAndOpenWorkspace(page);

    // Execution Inspector includes Observability & Workflow Audit Timeline
    await page.getByRole("button", { name: /execution inspector/i }).click();
    await expect(page.getByText(/observability & recovery telemetry/i)).toBeVisible();
    await expect(page.getByText(/workflow audit timeline/i)).toBeVisible();
    await expect(page.getByText("workflow.execution_completed")).toBeVisible();

    // Performance Insights card on Workflows page
    await page.goto("/workflows");
    await expect(page.getByText(/workflow execution & recovery insights/i)).toBeVisible();
    await expect(page.getByText("Success Rate", { exact: true })).toBeVisible();

    // Audit Trail page: summary, filter, and detail inspection
    await page.goto("/audit-trail");
    await expect(page.getByRole("heading", { name: "Audit Trail" })).toBeVisible();
    await expect(page.getByText("Total Events")).toBeVisible();
    await expect(page.getByText("Recovery Events", { exact: true })).toBeVisible();
    await expect(page.getByText("workflow.execution_completed").first()).toBeVisible();

    await page.getByLabel("Filter audit events by action").fill("workflow.execution_completed");
    await expect(page.getByText("workflow.execution_completed").first()).toBeVisible();

    await page.getByRole("button", { name: /inspect/i }).first().click();
    await expect(page.getByText(/sanitized technical metadata/i)).toBeVisible();
  });
});
