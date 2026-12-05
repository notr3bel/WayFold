import { expect, type Page } from "@playwright/test";
import { getRoleCredentials, type TestRole } from "../auth/credentials";

export async function loginAsRole(page: Page, role: TestRole): Promise<void> {
  const creds = getRoleCredentials(role);
  if (!creds) {
    throw new Error(
      `Missing live E2E credentials for role ${role}. Configure frontend/.env.e2e.local.`
    );
  }

  await page.goto("/login");
  await page.getByLabel(/email/i).fill(creds.email);
  await page.getByLabel(/password/i).fill(creds.password);
  await page.getByRole("button", { name: /sign in/i }).click();

  await expect(page).toHaveURL(/\/overview$/);
  await expect(page.getByLabel("Intent command bar")).toBeVisible();
}

export async function planObjective(page: Page, objective: string): Promise<void> {
  const input = page.getByLabel("Intent command bar");
  await input.fill(objective);
  await page.getByRole("button", { name: /plan workflow/i }).click();
}

export async function executeAndOpenWorkspace(page: Page): Promise<void> {
  const prevUrl = page.url();
  await page.getByRole("button", { name: /execute workflow/i }).click();
  const openBtn = page.getByRole("link", { name: /open adaptive workspace/i }).or(
    page.getByRole("button", { name: /open adaptive workspace/i })
  );
  await expect(openBtn.first()).toBeVisible({ timeout: 20_000 });
  await openBtn.first().click();
  await expect(page).not.toHaveURL(prevUrl);
  await expect(page).toHaveURL(/\/workflows\/[0-9a-f-]+$/i);
}
