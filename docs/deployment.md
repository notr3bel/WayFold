# Wayfold External Deployment Guide (Render + Vercel + Supabase)

This guide covers deploying **Wayfold** (verified `main` commit `4c977e0`, target release `v1.0.0`) using Vercel (`https://wayfold-sable.vercel.app`), Render **Oregon (US West)** (`https://wayfold-backend-us.onrender.com`), existing hosted Supabase (Mumbai `ap-south-1` PostgreSQL + Auth), and Google Gemini.

> **Security Note:** Use placeholder values only. Never commit `.env` files, API keys, JWT secrets, or database passwords.

---

## 1. Deployment Architecture

```text
Browser (HTTPS)
  ├──▶ Vercel (Next.js App Router, frontend/)
  │      ├── Supabase SSR Middleware (anon key)
  │      └── Static / Client Assets
  ├──▶ Supabase Auth (https://<project-ref>.supabase.co)
  │      └── JWKS (ES256/RS256) + Password Login
  └──▶ Render Web Service (Docker, backend/)
         ├── FastAPI + Uvicorn (:8000)
         ├── SSE Streaming + CSV Export + /api/v1/intents/impact-evidence
         ├── Google Gemini API (GEMINI_API_KEY, backend-only)
         └── Supabase PostgreSQL via `wayfold_runtime` (RLS-enforced)
```

---

## 2. Prerequisites

1. GitHub repository at `https://github.com/notr3bel/WayFold.git` (latest verified `main` commit `4c977e0`, release candidate tag `v1.0.0-rc.1`).
2. Existing Supabase project configured per [docs/SUPABASE_SETUP.md](SUPABASE_SETUP.md) with the **Supabase Data API disabled** (anonymous REST/GraphQL/RPC return `503`; Auth and FastAPI direct PostgreSQL remain `200`):
   - Alembic migrations applied at head (`20261202_0004`).
   - `backend/scripts/rls_policies.sql` and `backend/scripts/runtime_role.sql` applied.
   - Least-privilege `wayfold_runtime` PostgreSQL role provisioned.
   - Seed data and demo accounts (`ADMIN`, `OPERATOR`, `ANALYST`, `VIEWER`) created.
3. Valid `GEMINI_API_KEY` from Google AI Studio.
4. Render account (Docker Web Service) and Vercel account.

---

## 3. Render Backend Configuration

Create a **New Web Service** on Render connected to `https://github.com/notr3bel/WayFold.git`:

| Setting | Value |
| --- | --- |
| **Environment / Runtime** | `Docker` |
| **Branch** | `main` (or tag `v1.0.0-rc.1`) |
| **Region** | **Oregon (US West)** (required for Gemini Developer API free-tier regional eligibility) |
| **Root Directory** | `backend` |
| **Dockerfile Path** | `./Dockerfile` (relative to `backend`) |
| **Docker Build Context** | `.` (relative to `backend`) |
| **Health Check Path** | `/api/v1/health` |
| **Auto-Deploy** | Disabled or `main` (per release policy) |

- `backend/Dockerfile` runs as non-root user `app` and executes `uvicorn app.main:app --host 0.0.0.0 --port 8000`.
- Set `PORT=8000` in Render environment variables so Render routes traffic to port `8000` without modifying the verified `Dockerfile`.
- **Do not** run `alembic upgrade head` automatically on every container boot; run migrations manually over a direct/session (`5432`) connection when schemas change.
- **IPv4 Pooler Note:** Render outbound networking uses IPv4. Use the Supabase **Session Pooler (`:5432`)** or **Transaction Pooler (`:6543`)** host (`aws-0-<region>.pooler.supabase.com`) with username `wayfold_runtime.<project-ref>`. Wayfold automatically sets `statement_cache_size=0` when `:6543/` or `pooler.supabase.com` is detected.

---

## 4. Vercel Frontend Configuration

Create a **New Project** on Vercel importing `https://github.com/notr3bel/WayFold.git`:

| Setting | Value |
| --- | --- |
| **Framework Preset** | `Next.js` |
| **Root Directory** | `frontend` |
| **Install Command** | `npm ci` |
| **Build Command** | `npm run build` |
| **Output Directory** | `.next` (default; `next.config.ts` `output: "standalone"` is compatible with Vercel and Docker) |

- Because Next.js inlines `NEXT_PUBLIC_*` variables at build time, **redeploy Vercel** whenever `NEXT_PUBLIC_API_URL` changes.

---

## 5. Exact Environment Variable Names

### Backend (`backend/app/core/config.py` — Render Environment Variables)

| Variable | Required | Purpose | Sensitive | Source / Recommended Production Value |
| --- | --- | --- | --- | --- |
| `ENVIRONMENT` | Yes | Enables production fail-closed guards & JSON logging | No | `production` |
| `PORT` | Yes (Render) | Aligns Render port routing with Dockerfile `EXPOSE 8000` | No | `8000` |
| `RUNTIME_DATABASE_URL` | Yes | Least-privilege async PostgreSQL URL (`wayfold_runtime`) | Yes | `postgresql+asyncpg://wayfold_runtime.<ref>:<PASSWORD>@aws-0-<region>.pooler.supabase.com:6543/postgres` |
| `SUPABASE_URL` | Yes | Supabase project base URL & JWT `iss` derivation | No | `https://<your-project-ref>.supabase.co` |
| `SUPABASE_JWT_ALLOWED_ALGORITHMS` | Yes | Restricts accepted JWT signing algorithms | No | `["ES256","RS256"]` |
| `SUPABASE_JWKS_URL` | Optional | Explicit JWKS URL (defaults to `<SUPABASE_URL>/auth/v1/.well-known/jwks.json`) | No | `https://<your-project-ref>.supabase.co/auth/v1/.well-known/jwks.json` |
| `SUPABASE_JWT_AUDIENCE` | Optional | Expected JWT `aud` claim | No | `authenticated` |
| `SUPABASE_JWT_SECRET` | Conditional | Legacy HS256 secret (only if `"HS256"` is allowlisted) | Yes | Omit when using `ES256`/`RS256` |
| `CORS_ORIGINS` | Yes | JSON array of exact allowed HTTPS frontend origins | No | `["https://<your-app>.vercel.app"]` |
| `GEMINI_API_KEY` | Yes | Google Gemini API key for intent compilation | Yes | Google AI Studio key |
| `GEMINI_MODEL` | Optional | Gemini model identifier | No | `gemini-flash-lite-latest` |
| `GEMINI_TIMEOUT_SECONDS` | Optional | Per-attempt Gemini timeout (`1.0`–`60.0`) | No | `15.0` |
| `GEMINI_MAX_RETRIES` | Optional | Bounded Gemini retries (`0`–`5`) | No | `2` |
| `GEMINI_MAX_OUTPUT_TOKENS` | Optional | Max structured JSON output tokens (`128`–`4096`) | No | `1024` |
| `GEMINI_MAX_CONCURRENCY` | Optional | Asyncio semaphore limit (`1`–`50`) | No | `10` |
| `ENABLE_DOCS` | Yes | Disables `/docs`, `/redoc`, `/openapi.json` in production | No | `false` |
| `ENABLE_DEMO_FAILURE_INJECTION` | Yes | Must be `false` in production (enforced fail-closed) | No | `false` |
| `LOG_LEVEL` | Optional | Structured log level | No | `INFO` |
| `RATE_LIMIT_REQUESTS` | Optional | General API requests per window | No | `120` |
| `SENSITIVE_RATE_LIMIT_REQUESTS` | Optional | `/auth`, `/reports`, `/intents`, `/workflows` limit per window | No | `30` |
| `RATE_LIMIT_WINDOW_SECONDS` | Optional | Sliding-window duration in seconds | No | `60` |
| `DB_DISABLE_PREPARED_STATEMENTS` | Optional | Force `statement_cache_size=0` (auto-enabled for `:6543`/`pooler.supabase.com`) | No | `true` (if using pooler) |

> **Never** set `DATABASE_URL` with privileged `postgres` credentials on Render runtime unless running an explicit administrative task.

### Frontend (`Vercel Environment Variables`)

| Variable | Required | Purpose | Source / Recommended Production Value |
| --- | --- | --- | --- |
| `NEXT_PUBLIC_SUPABASE_URL` | Yes | Public Supabase project URL for browser/SSR auth | `https://<your-project-ref>.supabase.co` |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Yes | Public Supabase anon/publishable key | Supabase **Project Settings → API** |
| `NEXT_PUBLIC_API_URL` | Yes | Public HTTPS URL of the Render backend (no trailing slash) | `https://<your-render-service>.onrender.com` |

> **Never** expose `GEMINI_API_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `RUNTIME_DATABASE_URL`, `DATABASE_URL`, or demo passwords in `NEXT_PUBLIC_*` variables.

---

## 6. Supabase Authentication Configuration

In **Supabase Dashboard → Authentication → URL Configuration**:
- **Site URL:** `https://<your-app>.vercel.app`
- **Redirect URLs:**
  - `https://<your-app>.vercel.app/**`
  - `http://localhost:3000/**` (optional, for local verification)

In **Authentication → Providers → Email**:
- Keep **Allow new users to sign up** disabled if unrestricted public registration is not intended (demo/enterprise accounts are pre-provisioned).

---

## 7. CORS Configuration

- Set `CORS_ORIGINS=["https://<your-app>.vercel.app"]` on Render.
- Wildcard `"*"` is rejected by `Settings.validate_cors_origins`.
- `CORSMiddleware` allows `GET, POST, PUT, PATCH, DELETE, OPTIONS` and headers `Authorization, Content-Type, X-Organization-Id, X-Correlation-ID` with `allow_credentials=True`.
- If you add a custom domain later, include both origins in the JSON array: `["https://<your-app>.vercel.app","https://<custom-domain>"]`.

---

## 8. Recommended Deployment Order

1. **Configure Render backend service** (Docker runtime, Root Directory `backend`).
2. **Provision backend environment variables** on Render (`ENVIRONMENT=production`, `ENABLE_DEMO_FAILURE_INJECTION=false`, `ENABLE_DOCS=false`, `RUNTIME_DATABASE_URL`, `SUPABASE_*`, `GEMINI_API_KEY`, `PORT=8000`, temporary `CORS_ORIGINS=["http://localhost:3000"]` until Vercel URL is known).
3. **Deploy Render backend** and obtain `https://<your-render-service>.onrender.com`.
4. **Configure Vercel frontend project** (Root Directory `frontend`, `npm ci`, `npm run build`).
5. **Set Vercel environment variables** (`NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `NEXT_PUBLIC_API_URL=https://<your-render-service>.onrender.com`).
6. **Deploy Vercel frontend** and obtain `https://<your-app>.vercel.app`.
7. **Update Render `CORS_ORIGINS`** to `["https://<your-app>.vercel.app"]` (remove temporary localhost origin) and let Render redeploy.
8. **Update Supabase URL Configuration** (`Site URL` and `Redirect URLs`) to `https://<your-app>.vercel.app`.
9. **Verify `/api/v1/health`** and login flow.
10. **Execute the Post-Deployment Smoke Test Plan** below.

---

## 9. Health and Readiness Checks

- **Backend Health:** `GET https://<your-render-service>.onrender.com/api/v1/health` → expect HTTP `200` with `{"status":"ok","environment":"production","database":"ok"}`.
- **Docs Disabled:** `GET https://<your-render-service>.onrender.com/docs` → expect HTTP `404`.
- **Auth Guard:** `GET https://<your-render-service>.onrender.com/api/v1/intents/impact-evidence` (no token) → expect HTTP `401`.
- **Frontend Login Page:** `GET https://<your-app>.vercel.app/login` → expect HTTP `200`.

---

## 10. Post-Deployment Smoke Tests

Execute manually after deployment using pre-provisioned accounts (`ENABLE_DEMO_FAILURE_INJECTION` remains `false`; run controlled fault-injection demos locally):

1. Open `https://<your-app>.vercel.app` unauthenticated → renders **The Fold** public landing page; clicking **Launch Workspace** (`/intent`) redirects to `/login`.
2. Sign in as `ADMIN` via Supabase Auth → lands on **Intent Canvas (`/intent`)**; navigating to `/overview` loads dashboard metrics and alerts.
3. Run **Scenario A**: `"Investigate failed transactions over the last seven days"` → SSE execution completes, adaptive workspace renders findings and affected customers.
4. Run **Scenario B**: `"Compare the top three products by revenue over the last 30 days"` → ranked products and revenue chart render.
5. Run **Scenario C (Continuation)**: `"Compare these products by revenue over the last seven days"` → exact 3 products inherited with 7-day window.
6. Run **Scenario D**: `"Generate a revenue report for the previous calendar month"` → approval required → approve → execute → download CSV successfully.
7. Open **Impact Lab (`/impact-lab`)** → loads `impact-20261203T111439Z` benchmark evidence (`available: true`).
8. Open **Intelligence Studio (`/intelligence`)** → 4 tabs render Engine Overview, Playground, Capabilities, Execution & Recovery.
9. Open **Workflows (`/workflows`)** → restore a completed workflow without re-executing.
10. Direct route refresh on `/transactions`, `/reports`, `/audit-trail`, `/settings`, `/impact-lab` → loads cleanly in Light and Dark themes and mobile viewport.
11. Sign in as `VIEWER` → attempt report generation → rejected by backend (`403`) with clear UI message.
12. Sign out → redirects to `/login`; protected routes require re-authentication.

---

## 11. Troubleshooting

- **CORS error in browser:** Verify `CORS_ORIGINS` on Render is a valid JSON array matching the exact `https://` Vercel origin with no trailing slash.
- **`NEXT_PUBLIC_API_URL` points to old URL:** Trigger a fresh Vercel build/redeploy after updating `NEXT_PUBLIC_*` variables.
- **Database connection fails on Render:** Ensure `RUNTIME_DATABASE_URL` uses the Supabase IPv4 pooler host (`pooler.supabase.com:6543` or `:5432`) with `wayfold_runtime.<project-ref>`.
- **HTTP 401 on API calls:** Confirm `SUPABASE_URL` and `SUPABASE_JWT_ALLOWED_ALGORITHMS` match the Supabase project's JWT signing method (`ES256`/`RS256` JWKS).

---

## 12. Known Hosting Limitations

- **Free-Tier Cold Starts:** Render free-tier web services sleep after inactivity; first request after idle may take ~30–60s.
- **Cross-Region Latency:** Render Oregon (`us-west-2`) ↔ Supabase Mumbai (`ap-south-1`) incurs cross-region RTT on uncached API requests; frontend TanStack Query freshness policies (`src/lib/query-policies.ts`) mitigate repeat-navigation refetches.
- **Supabase Session Pooler Capacity:** Supabase Session Pooler (`:5432`) enforces a `15`-client session limit (`pool_size: 15`); avoid running high-pool-size local backend instances concurrently with the hosted Render service.
- **In-Memory Rate Limiting Behind Proxy:** `RateLimitMiddleware` keys by `request.client.host` (not spoofable `X-Forwarded-For`), so traffic through a shared Render proxy instance shares one per-IP bucket (`30` sensitive requests / `60s`, `120` general requests / `60s`).
- **Ephemeral Container Filesystem:** Render container disks reset on redeploy; all persistent state resides in Supabase PostgreSQL.
- **Single-Instance SSE & Execution:** Long-running SSE streams are bounded by `WORKFLOW_EXECUTION_TIMEOUT_SECONDS` (default `30s`) and Gemini `GEMINI_TIMEOUT_SECONDS` (`15s`).

---

## 13. Rollback to `v1.0.0-rc.1`

- **Render:** In Render Dashboard → **Events / Deploys**, select the deploy for commit `b7ea38f0ffb9f8c33e1e19773e00e2d56262702f` (`v1.0.0-rc.1`) and click **Rollback**.
- **Vercel:** In Vercel Dashboard → **Deployments**, promote the deployment built from `b7ea38f0ffb9f8c33e1e19773e00e2d56262702f` (`v1.0.0-rc.1`) to Production.

---

## 14. Local Docker Deployment Alternative

To run the full stack locally with Docker:

1. Copy `.env.example` to `.env`, `backend/.env.example` to `backend/.env`, and `frontend/.env.example` to `frontend/.env.local` (fill in real values).
2. Run:
   ```bash
   docker compose up --build
   ```
3. Backend listens on `http://localhost:8000` (`GET /api/v1/health`), frontend on `http://localhost:3000`.
