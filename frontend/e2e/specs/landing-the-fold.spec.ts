import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "../fixtures/wayfold";

test.describe("The Fold — Public Landing Experience", () => {
  test("renders publicly without authentication or backend availability @smoke", async ({
    page,
    errorMonitor,
    isMobile,
  }) => {
    // Block all backend API requests to prove backend independence
    await page.route("**/api/v1/**", (route) => route.abort("failed"));

    await page.goto("/");
    await expect(page).toHaveURL(/\/$/);

    await expect(
      page.getByRole("heading", { level: 1, name: "A shorter way to everything." })
    ).toBeVisible();
    await expect(
      page.getByText("Express your goal. Let the web find the way.")
    ).toBeVisible();
    await expect(page.getByText("SNH26 · Web Development · SNH-WD-05")).toBeVisible();

    // Signature Fold diagram present and accessible (vertical on mobile, SVG on desktop)
    if (isMobile) {
      await expect(
        page.getByLabel("Mobile vertical representation of The Fold execution pipeline")
      ).toBeVisible();
    } else {
      await expect(
        page.getByRole("img", {
          name: /Conceptual diagram of Wayfold folding sprawling navigation paths/i,
        })
      ).toBeVisible();
    }

    // Factual static metrics visible without private tenant data
    const bodyText = await page.locator("body").innerText();
    expect(bodyText).toContain("40%");
    expect(bodyText).toContain("17");
    expect(bodyText).toContain("15");
    expect(bodyText).toContain("3 / 3");
    expect(bodyText).not.toContain("Meridian Commerce");
    expect(bodyText).not.toContain("evaluator.admin");

    await errorMonitor.assertClean(page);
  });

  test("routes unauthenticated Launch Workspace visitors to /login?redirectTo=%2Foverview", async ({
    page,
    errorMonitor,
  }) => {
    await page.goto("/");
    await page.getByRole("link", { name: /Launch Workspace/i }).first().click();
    await expect(page).toHaveURL(/\/login\?redirectTo=%2Foverview/);
    await errorMonitor.assertClean(page);
  });

  test("allows authenticated users to enter /overview from the landing page", async ({
    page,
    loginAs,
    errorMonitor,
  }) => {
    await loginAs("ADMIN");
    await page.goto("/");
    await expect(
      page.getByRole("heading", { level: 1, name: "A shorter way to everything." })
    ).toBeVisible();

    await page.getByRole("link", { name: /Experience Wayfold/i }).click();
    await expect(page).toHaveURL(/\/overview$/);
    await expect(page.getByLabel("Intent command bar")).toBeVisible();
    await errorMonitor.assertClean(page);
  });

  test("keeps protected workspace routes and workflow deep links protected", async ({
    page,
    errorMonitor,
  }) => {
    void errorMonitor;
    for (const protectedPath of [
      "/overview",
      "/audit-trail",
      "/reports",
      "/workflows/11111111-1111-1111-1111-111111111111",
    ]) {
      await page.goto(protectedPath);
      await expect(page).toHaveURL(/\/login\?redirectTo=/);
    }
  });

  test("supports navigation anchors and reduced-motion preference", async ({
    page,
    errorMonitor,
    isMobile,
  }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/");

    if (isMobile) {
      await page.getByRole("button", { name: /Open navigation menu/i }).click();
      await page.locator('#public-mobile-nav a[href="#wayfold-engine"]').click();
    } else {
      await page.locator('header nav a[href="#wayfold-engine"]').click();
    }
    await expect(page).toHaveURL(/#wayfold-engine$/);
    await expect(
      page.getByRole("heading", { level: 2, name: "The Wayfold Engine" })
    ).toBeInViewport();

    const animDuration = await page
      .locator(".wf-fold-flow")
      .evaluate((el) => getComputedStyle(el).animationDuration);
    expect(Number.parseFloat(animDuration)).toBeLessThanOrEqual(0.001);

    await errorMonitor.assertClean(page);
  });

  test("passes accessibility and responsive layout across viewports without overflow", async ({
    page,
    errorMonitor,
  }) => {
    const viewports = [
      { width: 1440, height: 900 },
      { width: 1280, height: 800 },
      { width: 768, height: 1024 },
      { width: 390, height: 844 },
      { width: 320, height: 640 },
    ];

    for (const vp of viewports) {
      await page.setViewportSize(vp);
      await page.goto("/");
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth
      );
      expect(overflow, `Horizontal overflow at ${vp.width}x${vp.height}`).toBe(false);
    }

    // Mobile navigation drawer check at 390x844
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/");
    const menuBtn = page.getByRole("button", { name: /Open navigation menu/i });
    await expect(menuBtn).toBeVisible();
    await menuBtn.click();
    await expect(page.locator("#public-mobile-nav")).toBeVisible();
    await page.locator('#public-mobile-nav a[href="#engineering-evidence"]').click();
    await expect(page.locator("#public-mobile-nav")).toBeHidden();

    // Axe accessibility audit at desktop
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/");
    const results = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa"])
      .analyze();
    expect(results.violations).toEqual([]);

    await errorMonitor.assertClean(page);
  });
});
