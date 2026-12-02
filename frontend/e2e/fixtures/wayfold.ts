import { test as base } from "@playwright/test";
import { BrowserErrorMonitor } from "../helpers/error-monitor";
import { loginAsRole } from "../helpers/workflow";
import type { TestRole } from "../auth/credentials";

interface WayfoldFixtures {
  errorMonitor: BrowserErrorMonitor;
  loginAs: (role: TestRole) => Promise<void>;
}

export const test = base.extend<WayfoldFixtures>({
  errorMonitor: async ({ page }, use) => {
    const monitor = new BrowserErrorMonitor();
    monitor.attach(page);
    await use(monitor);
    await monitor.assertClean(page);
  },

  loginAs: async ({ page, errorMonitor }, use) => {
    void errorMonitor;
    await use(async (role: TestRole) => {
      await loginAsRole(page, role);
    });
  },
});

export { expect } from "@playwright/test";
