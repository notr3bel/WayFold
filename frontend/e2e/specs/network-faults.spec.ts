import { expect, test } from "../fixtures/wayfold";
import { executeAndOpenWorkspace, planObjective } from "../helpers/workflow";

test.describe("Simulated Network & Fault Scenarios", () => {
  test("displays safe error on HTTP 429 rate limit during planning", async ({
    page,
    loginAs,
    errorMonitor,
  }) => {
    errorMonitor.allowHttpStatus(429);
    await loginAs("ADMIN");

    await page.route("**/api/v1/intents/plan", async (route) => {
      await route.fulfill({
        status: 429,
        contentType: "application/json",
        body: JSON.stringify({
          error: { code: "rate_limited", message: "Too many requests. Retry shortly." },
        }),
      });
    });

    await planObjective(page, "Compare the top three products by revenue over the last 30 days");
    await expect(page.getByText(/too many requests/i)).toBeVisible();
  });

  test("handles workspace restoration 500 error with retry state", async ({
    page,
    loginAs,
    errorMonitor,
  }) => {
    errorMonitor.allowHttpStatus(500);
    await loginAs("ADMIN");

    await page.route("**/api/v1/workflows/*/workspace", async (route) => {
      await route.fulfill({
        status: 500,
        contentType: "application/json",
        body: JSON.stringify({
          error: { code: "internal_error", message: "Temporary workspace store outage." },
        }),
      });
    });

    await page.goto("/workflows/11111111-1111-1111-1111-111111111111");
    await expect(page.getByText(/temporary workspace store outage/i)).toBeVisible();
    await expect(page.getByRole("button", { name: /retry/i })).toBeVisible();
  });

  test("handles report CSV download 503 failure gracefully", async ({
    page,
    loginAs,
    errorMonitor,
  }) => {
    errorMonitor.allowHttpStatus(503);
    await loginAs("ADMIN");

    await planObjective(page, "Generate a revenue report for the previous calendar month");
    await page.getByRole("button", { name: /approve plan/i }).click();
    await executeAndOpenWorkspace(page);

    await page.route("**/api/v1/reports/export*", async (route) => {
      await route.fulfill({ status: 503, body: "Service Unavailable" });
    });

    await page.getByRole("button", { name: /download csv/i }).click();
    await expect(page.getByText(/export failed \(503\)/i)).toBeVisible();
  });
});
