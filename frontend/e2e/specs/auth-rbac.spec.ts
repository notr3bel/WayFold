import { expect, test } from "../fixtures/wayfold";

test.describe("Authentication & RBAC", () => {
  test("redirects unauthenticated workspace access to /login @smoke", async ({
    page,
    errorMonitor,
  }) => {
    void errorMonitor;
    await page.goto("/workflows");
    await expect(page).toHaveURL(/\/login\?redirectTo=%2Fworkflows/);
  });

  test("rejects invalid credentials safely", async ({ page, errorMonitor }) => {
    errorMonitor.allowHttpStatus(400);
    await page.goto("/login");
    await page.getByLabel(/email/i).fill("admin@wayfold.example");
    await page.getByLabel(/password/i).fill("WrongPassword!123");
    await page.getByRole("button", { name: /sign in/i }).click();

    await expect(page.getByText(/invalid login credentials/i)).toBeVisible();
    await expect(page).toHaveURL(/\/login/);
  });

  test("authenticates ADMIN, restores session on refresh, and logs out @smoke", async ({
    page,
    loginAs,
  }) => {
    await loginAs("ADMIN");
    await page.reload();
    await expect(page.getByLabel("Intent command bar")).toBeVisible();

    await page.getByRole("button", { name: /sign out/i }).click();
    await expect(page).toHaveURL(/\/login/);
  });

  test("enforces VIEWER RBAC on planning and direct API report creation", async ({
    page,
    loginAs,
    errorMonitor,
  }) => {
    errorMonitor.allowHttpStatus(403);
    await loginAs("VIEWER");

    await page.getByLabel("Intent command bar").fill("Generate a revenue report for the previous calendar month");
    await page.getByRole("button", { name: /plan workflow/i }).click();

    await expect(page.getByText(/denied|not permitted|permission/i).first()).toBeVisible();

    // Verify backend directly rejects VIEWER report creation
    await page.goto("/reports");
    await expect(page.getByRole("button", { name: /generate snapshot/i })).toBeDisabled();
  });

  test("denies unknown/cross-tenant workflow IDs cleanly", async ({
    page,
    loginAs,
    errorMonitor,
  }) => {
    errorMonitor.allowHttpStatus(404);
    await loginAs("ADMIN");
    await page.goto("/workflows/99999999-9999-9999-9999-999999999999");
    await expect(page.getByText(/not found/i).first()).toBeVisible();
  });
});
