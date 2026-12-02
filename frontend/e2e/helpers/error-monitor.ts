import { expect, type Page, type Response } from "@playwright/test";

export interface RuntimeDiagnostics {
  pageErrors: string[];
  consoleErrors: string[];
  httpErrors: string[];
}

export class BrowserErrorMonitor {
  readonly diagnostics: RuntimeDiagnostics = {
    pageErrors: [],
    consoleErrors: [],
    httpErrors: [],
  };

  private allowedStatuses = new Set<number>();
  private allowedConsolePatterns: RegExp[] = [];
  private attached = false;

  allowHttpStatus(status: number): void {
    this.allowedStatuses.add(status);
  }

  allowConsolePattern(pattern: RegExp): void {
    this.allowedConsolePatterns.push(pattern);
  }

  attach(page: Page): void {
    if (this.attached) return;
    this.attached = true;

    page.on("pageerror", (err) => {
      this.diagnostics.pageErrors.push(`${err.name}: ${err.message}`);
    });

    page.on("console", (msg) => {
      if (msg.type() !== "error") return;
      const text = msg.text();
      if (this.allowedConsolePatterns.some((pat) => pat.test(text))) {
        return;
      }
      // Browser logs 4xx/5xx network errors as console errors; ignore favicon 404 or explicitly allowed statuses
      if (msg.location()?.url?.includes("favicon.ico")) {
        return;
      }
      if (
        text.includes("Failed to load resource") &&
        (this.allowedStatuses.size > 0 || text.includes("404 (Not Found)"))
      ) {
        if (this.diagnostics.httpErrors.length === 0) {
          return;
        }
      }
      this.diagnostics.consoleErrors.push(text);
    });

    page.on("response", (res: Response) => {
      const status = res.status();
      if (status < 400) return;
      if (this.allowedStatuses.has(status)) return;

      const url = res.url();
      // Ignore favicon or non-app noise
      if (url.includes("favicon.ico")) return;
      const sanitizedUrl = url.split("?")[0] ?? url;
      if (status >= 500 || sanitizedUrl.includes("/api/v1/")) {
        this.diagnostics.httpErrors.push(`${status} ${res.request().method()} ${sanitizedUrl}`);
      }
    });
  }

  async assertClean(page: Page): Promise<void> {
    const overlay = page.locator("nextjs-portal");
    if ((await overlay.count()) > 0) {
      const overlayText = await overlay.first().textContent().catch(() => "");
      if (overlayText && /runtime error|unhandled/i.test(overlayText)) {
        this.diagnostics.pageErrors.push(`Next.js error overlay: ${overlayText.slice(0, 240)}`);
      }
    }

    expect(
      this.diagnostics.pageErrors,
      `Unexpected uncaught page errors: ${JSON.stringify(this.diagnostics.pageErrors)}`
    ).toEqual([]);
    expect(
      this.diagnostics.consoleErrors,
      `Unexpected browser console errors: ${JSON.stringify(this.diagnostics.consoleErrors)}`
    ).toEqual([]);
    expect(
      this.diagnostics.httpErrors,
      `Unexpected HTTP errors: ${JSON.stringify(this.diagnostics.httpErrors)}`
    ).toEqual([]);
  }
}
