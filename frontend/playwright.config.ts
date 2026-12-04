import fs from "fs";
import path from "path";
import { defineConfig, devices } from "@playwright/test";

function loadEnvFile(filePath: string) {
  if (!fs.existsSync(filePath)) return;
  const lines = fs.readFileSync(filePath, "utf-8").split(/\r?\n/);
  for (const line of lines) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith("#")) continue;
    const eqIdx = trimmed.indexOf("=");
    if (eqIdx === -1) continue;
    const key = trimmed.slice(0, eqIdx).trim();
    const val = trimmed.slice(eqIdx + 1).trim();
    if (!(key in process.env)) {
      process.env[key] = val;
    }
  }
}

loadEnvFile(path.resolve(__dirname, ".env.e2e.local"));

const isLive = process.env.E2E_LIVE === "1";
const isCI = Boolean(process.env.CI);
const frontendPort = isLive ? 3000 : 3001;
const baseURL = isLive
  ? process.env.E2E_FRONTEND_URL || `http://localhost:${frontendPort}`
  : process.env.E2E_MODE_A_FRONTEND_URL || `http://localhost:${frontendPort}`;
const backendPort = isLive ? 8000 : 8011;
const authPort = 54322;
const backendURL = isLive
  ? process.env.E2E_BACKEND_URL || `http://127.0.0.1:${backendPort}`
  : process.env.E2E_MODE_A_BACKEND_URL || `http://127.0.0.1:${backendPort}`;

const backendPython =
  process.env.E2E_PYTHON ||
  (process.platform === "win32"
    ? path.resolve(__dirname, "../backend/.venv/Scripts/python.exe")
    : "python");

export default defineConfig({
  testDir: "./e2e/specs",
  fullyParallel: false,
  forbidOnly: isCI,
  retries: isCI ? 1 : 0,
  workers: 1,
  timeout: 45_000,
  expect: {
    timeout: 10_000,
  },
  reporter: [
    ["list"],
    ["html", { outputFolder: "playwright-report", open: "never" }],
  ],
  use: {
    baseURL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "retain-on-failure",
    actionTimeout: 10_000,
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } },
    },
    {
      name: "firefox",
      use: { ...devices["Desktop Firefox"], viewport: { width: 1440, height: 900 } },
    },
    {
      name: "webkit",
      use: { ...devices["Desktop Safari"], viewport: { width: 1440, height: 900 } },
    },
    {
      name: "mobile-chromium",
      use: { ...devices["Pixel 7"] },
    },
    {
      name: "mobile-webkit",
      use: { ...devices["iPhone 14"] },
    },
  ],
  webServer: isLive
    ? undefined
    : [
        {
          command: `"${backendPython}" scripts/e2e_test_server.py`,
          cwd: path.resolve(__dirname, "../backend"),
          url: `${backendURL}/api/v1/health`,
          reuseExistingServer: process.env.E2E_REUSE_SERVER === "1",
          timeout: 30_000,
          env: {
            E2E_FRONTEND_ORIGIN: baseURL,
            E2E_API_PORT: String(backendPort),
            E2E_AUTH_PORT: String(authPort),
          },
        },
        {
          command: `npx next build && npx next start --port ${frontendPort}`,
          cwd: __dirname,
          url: `${baseURL}/login`,
          reuseExistingServer: process.env.E2E_REUSE_SERVER === "1",
          timeout: 120_000,
          env: {
            NEXT_DIST_DIR: ".next-e2e",
            NEXT_PUBLIC_SUPABASE_URL: `http://127.0.0.1:${authPort}`,
            NEXT_PUBLIC_SUPABASE_ANON_KEY: "e2e-deterministic-anon-key",
            NEXT_PUBLIC_API_URL: backendURL,
          },
        },
      ],
});
