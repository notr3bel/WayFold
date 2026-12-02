# Wayfold Browser Verification Guide (Playwright + Axe-core)

Wayfold uses **Playwright** and **@axe-core/playwright** for automated end-to-end functional, runtime, security, accessibility, and responsive browser verification.

## 1. Installation

```bash
cd frontend
npm ci
npx playwright install chromium
# Optional for cross-browser verification:
npx playwright install firefox webkit
```

## 2. Two Separated Testing Modes

### Mode A — Deterministic Browser CI (Default)
- Runs with **zero external secrets** (no Gemini API key, no Supabase credentials, no production DB).
- Playwright automatically starts:
  1. `backend/scripts/e2e_test_server.py` (FastAPI + temporary SQLite `backend/e2e_test.db` on port `8011` + local HS256 auth server on port `54322`, with `DeterministicE2EIntentProvider`).
  2. An isolated production Next.js server (`NEXT_DIST_DIR=.next-e2e`, port `3001`) so it never collides with running local dev servers on ports `3000`/`8000`.

### Mode B — Live Integration Browser Verification (`E2E_LIVE=1`)
- Connects to real Supabase Auth, real FastAPI (`wayfold_runtime`), real PostgreSQL, and real Gemini.
- Setup:
  1. Copy `frontend/.env.e2e.example` to `frontend/.env.e2e.local` (gitignored).
  2. Populate dedicated synthetic test account credentials (`E2E_ADMIN_EMAIL`, `E2E_ADMIN_PASSWORD`, etc.).
  3. Start your local backend (`8000`) and frontend (`3000`), then run:
     ```bash
     cd frontend
     npm run test:e2e:live
     ```
- Never upload live-mode traces or screenshots to public CI artifacts.

## 3. Commands

| Command | Purpose |
|---|---|
| `npm run test:e2e -- --project=chromium` | Run full deterministic Chromium suite |
| `npm run test:e2e:smoke` | Run critical `@smoke` tests on Chromium |
| `npm run test:e2e:all-browsers` | Run across Chromium, Firefox, WebKit, Mobile Chrome, Mobile Safari |
| `npm run test:e2e:ui` | Open Playwright interactive UI mode |
| `npm run test:e2e:headed` | Run tests in a visible browser window |
| `npm run test:e2e:debug` | Step through tests with Playwright Inspector |
| `npm run test:e2e:report` | View the HTML test report |
| `npx playwright show-trace test-results/<dir>/trace.zip` | Inspect a failure trace in Trace Viewer |
| `npm run test:e2e:live` | Run opt-in `@live` tests against real Supabase/Gemini |

## 4. Runtime Error Monitoring & Security

Every test using `e2e/fixtures/wayfold.ts` attaches `BrowserErrorMonitor`, which fails the test on:
- Uncaught JS exceptions (`pageerror`) and React Hook-order / hydration errors
- Unexpected browser `console.error` messages
- Unexpected HTTP `5xx` or `/api/v1/*` `4xx` responses (unless explicitly allowlisted via `errorMonitor.allowHttpStatus(...)`)
- Next.js runtime error overlays

## 5. Troubleshooting

- **Port or `.next/dev/lock` conflicts**: Mode A uses dedicated ports (`3001`, `8011`, `54322`) and `NEXT_DIST_DIR=.next-e2e` so your local dev server on `3000`/`8000` can remain running.
- **Browser launch errors**: Re-run `npx playwright install chromium` (and `npx playwright install-deps chromium` on Linux).
