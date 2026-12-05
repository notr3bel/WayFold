# Wayfold

**A shorter way to everything.**  
*Express your goal. Let the web find the way.*

[![CI](https://github.com/notr3bel/WayFold/actions/workflows/ci.yml/badge.svg)](https://github.com/notr3bel/WayFold/actions/workflows/ci.yml)
[![Next.js](https://img.shields.io/badge/Next.js-16.4.6-173E43?style=flat-square)](frontend/package.json)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.165.0-39777D?style=flat-square)](backend/requirements.lock)
[![Supabase](https://img.shields.io/badge/Supabase-Auth%20%2B%20PostgreSQL%20RLS-173E43?style=flat-square)](docs/SUPABASE_SETUP.md)
[![Gemini](https://img.shields.io/badge/Gemini-Structured%20Intent%20Compiler-C36C48?style=flat-square)](backend/app/intelligence/gemini_provider.py)

**Live Application:** [wayfold-sable.vercel.app](https://wayfold-sable.vercel.app) · **Backend Health:** [wayfold-backend-us.onrender.com/api/v1/health](https://wayfold-backend-us.onrender.com/api/v1/health) · **Hackathon:** SpectoV SNH26 (Web Development — Problem Statement 05: **WebIntentOS**)

> **Visual Identity:** Porcelain & Petrol — Primary Petrol `#173E43`, Secondary Teal `#39777D`, Accent Terracotta `#C36C48`, Background Porcelain `#F5F4EF`, Text `#243337`.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Problem Statement and Context](#problem-statement-and-context)
- [Solution and Core Innovation](#solution-and-core-innovation)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [Intent-to-Execution Lifecycle](#intent-to-execution-lifecycle)
- [Technology Stack](#technology-stack)
- [Security Architecture](#security-architecture)
- [Workflow Execution and Recovery](#workflow-execution-and-recovery)
- [Contextual Intelligence](#contextual-intelligence)
- [Adaptive Workspace Engine](#adaptive-workspace-engine)
- [Impact Lab and Benchmark Evidence](#impact-lab-and-benchmark-evidence)
- [Engineering Quality and Testing](#engineering-quality-and-testing)
- [Application Screenshots](#application-screenshots)
- [Repository Structure](#repository-structure)
- [Local Development Setup](#local-development-setup)
- [Deployment Architecture](#deployment-architecture)
- [Demonstration Guide](#demonstration-guide)
- [Limitations and Future Roadmap](#limitations-and-future-roadmap)
- [Third-Party Technology and AI Disclosure](#third-party-technology-and-ai-disclosure)
- [Author and Hackathon Information](#author-and-hackathon-information)

---

## Project Overview

**Wayfold** is an intent-native enterprise web platform built for **SpectoV SNH26 (Problem Statement 05: WebIntentOS)**. Instead of forcing users to navigate across fragmented dashboards, filters, and export forms, Wayfold transforms natural-language business objectives into permission-validated, dependency-ordered application workflows and task-specific adaptive workspaces.

How Wayfold differs from other paradigms:

- **Unlike traditional menu-driven enterprise apps:** Users express a goal once (`Ctrl+K` / Intent Command Bar) rather than manually stitching together multi-page filters and tables.
- **Unlike conversational chatbot overlays:** Wayfold does not return free-form chat prose; it compiles objectives into typed `CompiledIntent` schemas, builds a deterministic DAG of registered application actions, and renders interactive data visualizations and tables.
- **Unlike unrestricted AI agents:** Gemini never holds database credentials, never generates arbitrary SQL, and never executes code. Deterministic backend application code controls planning, RBAC, PostgreSQL Row-Level Security (RLS), human approvals, and outcome verification.

Wayfold operates within its own application domain (a synthetic enterprise commerce & payment operations dataset) and does not automate arbitrary external third-party websites.

---

## Problem Statement and Context

Modern operational web applications impose high cognitive and navigational overhead on teams:

- **Fragmented navigation & context switching:** Investigating a payment failure or comparing top products requires jumping across overview metrics, transaction ledgers, customer profiles, product catalogs, and report builders.
- **Manual workflow construction:** Analysts repeat identical multi-step filter, sort, and export sequences across pages.
- **Permission-sensitive operations:** Enterprise actions require strict role boundaries (`ADMIN`, `OPERATOR`, `ANALYST`, `VIEWER`) and explicit human approval before creating persisted artifacts.

**Target Users:** Operations teams, business analysts, enterprise administrators, and authorized read-only operational viewers. The implemented demonstration domain models synthetic retail and payment settlement operations (customers, products, transactions, line items, gateway lifecycle events, and analytical reports).

---

## Solution and Core Innovation

Wayfold separates **semantic intent extraction** from **deterministic planning, authorization, and execution**:

1. **Structured Intent:** Gemini compiles a natural-language objective into a strict Pydantic `CompiledIntent` JSON schema (`response_json_schema`, `temperature=0.0`).
2. **Validated Parameters:** Deterministic normalization resolves relative UTC dates, payment gateway aliases, and clarification prompts.
3. **Role-Aware Execution Plan:** `PolicyEngine` validates every required action against the user's PostgreSQL-authoritative organization role.
4. **Optimized Dependency Graph:** `DeterministicWorkflowPlanner` constructs a DAG, deduplicates identical read-only steps (`WorkflowOptimizer`), and validates topological order (`O(V log V + E)`).
5. **Approval Where Required:** Mutating actions (`generate_report`) pause for explicit human approval (`POST /api/v1/workflows/{id}/approve`) before execution.
6. **Registered Application Actions:** `WorkflowExecutor` runs only allowlisted, parameterized Python action handlers against PostgreSQL.
7. **Verified Execution Outcomes:** `verify_action_output` validates typed Pydantic artifacts and persisted state before marking steps `passed`.
8. **Adaptive Workspace:** `compose_workspace` assembles a versioned `v2.0` layout contract rendered by an allowlisted frontend component registry.
9. **Audit Records:** Every plan, approval, execution claim, recovery attempt, and CSV export writes to an append-only `audit_logs` table.
10. **Contextual Follow-Up Opportunities:** Completed workspaces expose contextual continuation actions that inherit exact validated entity IDs and lineage.

---

## Key Features

- **Intent Command Interface:** Global `Ctrl+K` command bar for submitting natural-language objectives and contextual follow-ups.
- **Structured Intent Compiler:** Async `google-genai` compiler (`gemini-flash-lite-latest`) with pre-call prompt-injection screening, bounded timeouts, retries, and concurrency semaphores.
- **Deterministic DAG Planner & Optimizer:** Topological sorting, cycle rejection, parallel stage grouping, and read-only action deduplication.
- **17 Registered Action Handlers (`16` User-Facing + `1` Internal Fallback):** Parameterized, tenant-scoped SQLAlchemy handlers across transactions, failures (`analyze_failures` + internal `analyze_failures_fallback`), gateways, customers, products, revenue, reports, and workspace composition, supporting `15` executable domain/compound intent types (`17` total `IntentType` values including `CLARIFICATION_REQUIRED` and `UNSUPPORTED`).
- **Role-Aware Capability Validation:** Fail-closed backend RBAC (`ADMIN`, `OPERATOR`, `ANALYST`, `VIEWER`) enforced independently of UI visibility.
- **Adaptive Workspaces:** Deterministic `v2.0` contracts rendered via an allowlisted React + Recharts registry (`24` component keys, `14` renderer components).
- **Execution Timeline & Inspector:** Step-by-step DAG graph/list preview, artifact inspection, verification status, and audit timeline.
- **Authenticated SSE Execution Streaming:** Fetch-based `POST /api/v1/workflows/{id}/execute/stream` with `Authorization: Bearer` headers (never tokens in URLs) and reconnection safety.
- **Contextual Follow-Ups:** Exact entity ID inheritance, historical period inheritance, explicit override precedence, and lineage tracking.
- **Human-in-the-Loop Approvals:** Explicit approval/rejection gates with SHA-256 plan digest integrity and TTL checks.
- **Durable Recovery & Resilience:** Typed failure classification, bounded exponential-backoff retries, registered fallbacks (`analyze_failures_fallback`), checkpoint resumption, atomic lease fencing, and idempotent report creation.
- **Audit Trail (`/audit-trail`):** Filterable append-only audit log with event inspection.
- **Intelligence Studio (`/intelligence`):** 4-tab transparency console (Engine Overview, Intent Playground, Capability Explorer, Execution & Recovery).
- **Impact Lab (`/impact-lab`):** Reproducible synthetic benchmark evidence paired with separated live tenant telemetry.
- **Operational Dashboards & Exports:** Overview, Transactions, Customers, Products, Reports, CSV export (with formula-injection sanitization), Settings, responsive desktop/mobile layouts, Light/Dark themes, and query-specific TanStack Query caching.

---

## System Architecture

```mermaid
flowchart LR
  User["Browser (Next.js App Router)"] -->|"HTTPS / Supabase Auth"| SupaAuth["Supabase Auth (ES256/RS256 JWKS)"]
  User -->|"Bearer JWT + API / Fetch SSE"| FastAPI["FastAPI Backend (Render Oregon)"]

  subgraph AuthBoundary["Authorization & Tenant Context Boundary"]
    FastAPI --> JWT["JWT Verification (PyJWT + JWKS)"]
    JWT --> Ctx["get_current_context (DB Role + Tenant)"]
    Ctx --> RLS["Transaction-Scoped RLS (set_config)"]
  end

  subgraph ControlPlane["AI Compilation vs Deterministic Control Plane"]
    Ctx --> Compiler["Gemini Intent Compiler (Structured JSON Only)"]
    Compiler -->|"CompiledIntent"| Normalizer["Deterministic Normalizer & Context Resolver"]
    Normalizer --> Planner["Deterministic DAG Planner + Optimizer + PolicyEngine"]
  end

  subgraph ExecutionPlane["Execution, Verification & Persistence"]
    Planner --> Executor["WorkflowExecutor (17 Registered Handlers: 16 + 1 Fallback)"]
    Executor --> Verifier["Outcome Verifier & Recovery Policies"]
    Verifier --> Composer["Adaptive Workspace Composer (v2.0)"]
    Executor -->|"wayfold_runtime (Least-Privilege)"| PG["Supabase PostgreSQL (12 RLS Tables + Audit Logs)"]
    Composer -->|"SSE / JSON / CSV"| User
  end
```

---

## Intent-to-Execution Lifecycle

```mermaid
flowchart TD
  Submit["1. Objective Submission"] --> Guard{"2. Pre-Check & Gemini Compile"}
  Guard -->|"Disallowed / Prompt Injection"| Unsupported["Unsupported Response"]
  Guard -->|"Ambiguous Parameters"| Clarify["Clarification Flow"]
  Clarify --> Guard
  Guard -->|"Valid CompiledIntent"| Normalize["3. Deterministic Normalization & Context Resolution"]
  Normalize --> Auth{"4. Role & Capability Authorization"}
  Auth -->|"Denied (403)"| Denied["Authorization Denial"]
  Auth -->|"Permitted"| Plan["5. DAG Planning, Optimization & SHA-256 Digest"]
  Plan --> ApproveGate{"6. Requires Approval?"}
  ApproveGate -->|"Yes (e.g., generate_report)"| WaitApprove["Await Human Approval / Rejection"]
  WaitApprove -->|"Rejected"| Rejected["Workflow Rejected"]
  WaitApprove -->|"Approved"| Claim["7. Atomic Execution Claim & Lease"]
  ApproveGate -->|"No (Read-Only)"| Claim
  Claim --> Execute["8. Parallel Wave Execution & Outcome Verification"]
  Execute -->|"Transient Failure"| Retry["Bounded Retry / Registered Fallback"]
  Retry -->|"Recovered"| Compose
  Retry -->|"Interrupted / Exhausted"| Failed["Safe Failure / Checkpoint Resumption"]
  Execute -->|"Verified Passed"| Compose["9. Adaptive Workspace Composition + Audit Log"]
```

---

## Technology Stack

| Layer | Technology | Version / Source |
| --- | --- | --- |
| **Frontend Framework** | Next.js (App Router), React, TypeScript | `next ^16.4.6`, `react ^19.0.0`, `typescript ^5.7.3` |
| **Styling & UI** | Tailwind CSS v4, Lucide Icons, Motion | `tailwindcss ^4.0.9`, `lucide-react ^0.475.0`, `motion ^12.4.7` |
| **State & Data Fetching** | TanStack Query, Zustand, React Hook Form, Zod | `@tanstack/react-query ^5.66.0`, `zustand ^5.0.3`, `zod ^4.6.7` |
| **Visualization** | Recharts | `recharts ^2.15.1` |
| **Backend Framework** | FastAPI, Uvicorn, Pydantic v2, Structlog | `fastapi==0.165.0`, `uvicorn==0.55.0`, `pydantic==2.14.4`, `structlog==25.5.0` |
| **Database & Migrations** | PostgreSQL (Supabase), SQLAlchemy (async), asyncpg, Alembic | `SQLAlchemy==2.1.9`, `asyncpg==0.32.0`, `alembic==1.20.1` |
| **Authentication** | Supabase Auth (`@supabase/ssr`, `@supabase/supabase-js`), PyJWT | `@supabase/ssr ^0.6.1`, `PyJWT==2.15.1` |
| **AI Integration** | Google Gen AI SDK (`gemini-flash-lite-latest`) | `google-genai==1.75.0` |
| **Testing & Quality** | Pytest, Ruff, Vitest, Testing Library, Playwright, axe-core | `vitest ^5.1.2`, `@playwright/test ^1.65.2`, `@axe-core/playwright ^4.14.1` |
| **CI/CD & Packaging** | GitHub Actions, Docker (non-root `app` & `nextjs`) | [ci.yml](.github/workflows/ci.yml), [backend/Dockerfile](backend/Dockerfile), [frontend/Dockerfile](frontend/Dockerfile) |
| **Hosting** | Vercel (Frontend), Render Oregon (Backend), Supabase Mumbai (`ap-south-1`) | [docs/deployment.md](docs/deployment.md) |

---

## Security Architecture

Wayfold implements layered application, database, and AI boundary controls (these are implemented engineering controls, not a formal penetration test or compliance certification such as SOC 2 or ISO 27001):

- **JWT & JWKS Verification:** [security.py](backend/app/core/security.py) validates signature, `exp`, `iss`, `aud`, required claims, and allowlisted algorithms (`ES256`, `RS256` via cached `PyJWKClient`; `alg=none` rejected).
- **Database-Authoritative RBAC:** Roles (`ADMIN`, `OPERATOR`, `ANALYST`, `VIEWER`) are resolved from PostgreSQL `organization_memberships` on every request, never from client claims.
- **PostgreSQL Row-Level Security & Least-Privilege Runtime Role:** Production requires `RUNTIME_DATABASE_URL` connected as `wayfold_runtime` (non-superuser, `NOBYPASSRLS`, no DDL, no `audit_logs` `UPDATE`/`DELETE`). [deps.py](backend/app/api/v1/deps.py) binds transaction-scoped `set_config('app.current_user_id', ..., true)` and `set_config('app.current_organization_id', ..., true)`.
- **Network & API Hardening:** Restricted `CORS_ORIGINS` (wildcards rejected at startup), bounded request bodies (`MAX_REQUEST_BODY_BYTES`), sliding-window rate limiting (`120` general / `30` sensitive requests per `60s`), CSV formula-injection neutralization, and sensitive log redaction.
- **AI & Execution Boundaries:** Deterministic pre-checks reject destructive/credential prompts; Gemini outputs only strict `CompiledIntent` JSON; only allowlisted actions run; plans are protected by SHA-256 digests and TTLs; mutations require human approval and `(organization_id, idempotency_key)` uniqueness.
- **Frontend Cache Isolation:** [providers.tsx](frontend/src/components/shared/providers.tsx) and [app-shell.tsx](frontend/src/components/layout/app-shell.tsx) cancel in-flight queries and clear `QueryClient` on `SIGNED_OUT`, `USER_UPDATED`, identity switches, and org/role changes.

---

## Workflow Execution and Recovery

- **DAG Execution:** [executor.py](backend/app/execution/executor.py) executes topologically sorted steps in bounded parallel waves (`EXECUTION_MAX_CONCURRENCY=3`) with isolated async sessions.
- **Atomic Lease Fencing:** `execution_claims.py` prevents duplicate concurrent runs via atomic `UPDATE` claims, `execution_generation` fencing, and `EXECUTION_LEASE_SECONDS=45`.
- **Typed Failure Recovery:** `failure_classifier.py` and `recovery_policies.py` apply bounded exponential-backoff retries (`RETRY_MAX_ATTEMPTS=3`) for transient errors (`TRANSIENT_TIMEOUT`, `TRANSIENT_NETWORK`, `RATE_LIMITED`, `DATABASE_UNAVAILABLE`) while failing fast on permanent errors (`VALIDATION_FAILED`, `AUTHORIZATION_DENIED`).
- **Registered Fallbacks & Checkpoints:** When `transaction_events` corroboration is unavailable, `analyze_failures_fallback` aggregates from `transactions` and discloses `missing_evidence`. `POST /api/v1/workflows/{id}/resume` revalidates permissions, approvals, and plan digests before reusing verified checkpoints.
- **Controlled Fault Injection:** `ENABLE_DEMO_FAILURE_INJECTION` defaults to `false`, is rejected at startup when `ENVIRONMENT=production`, and is restricted to `ADMIN` in `DEMO_ORGANIZATION_SLUG` for isolated testing.

---

## Contextual Intelligence

Wayfold supports multi-turn operational workflows without losing entity precision:

- **Initial Objective:** `"Compare the top three products by revenue over the last 30 days."`
- **Follow-Up Objective:** `"Compare these same products by revenue over the last seven days."`

The backend context resolver ([intent_service.py](backend/app/services/intent_service.py) & [handlers.py](backend/app/execution/handlers.py)):
1. Inherits exact validated `product_ids` from the parent workflow's verified artifact (never substituting unrelated products if a subset is inaccessible).
2. Inherits historical reporting periods when no new window is specified, while giving explicit overrides (e.g., `"last seven days"`) strict precedence.
3. Records `context_provenance` and parent workflow lineage while re-running fresh RBAC and approval checks.

---

## Adaptive Workspace Engine

`compose_workspace` deterministically builds a versioned `WorkspaceCompositionResult` (`schema_version="2.0"`) tailored to the executed intent (`investigation`, `comparison`, `report`, `search`, `customer_analysis`, `product_analysis`, `revenue_analysis`, `compound_objective`):

- **Allowlisted Frontend Registry:** [component-registry.tsx](frontend/src/features/workspace/component-registry.tsx) maps **24** allowlisted `component_type` keys to **14** trusted React + Recharts components with a safe fallback card for unknown types.
- **Persistence & Restoration:** `GET /api/v1/workflows/{id}/workspace` restores completed workspaces from persisted `WorkflowStep` artifacts without re-executing actions or calling Gemini.

---

## Impact Lab and Benchmark Evidence

Committed evidence in [docs/benchmarks/impact_evidence.json](docs/benchmarks/impact_evidence.json) (`benchmark_id: impact-20261203T111439Z`, `source_commit: 907adf1`):

| Scenario | Manual Interactions | Intent Interactions | Interaction Reduction | Outcome Equivalence |
| --- | ---: | ---: | ---: | --- |
| Product comparison | 6 | 3 | **50.0%** | Matched (4/4 invariants) |
| Approval-based revenue report | 5 | 4 | **20.0%** | Matched (4/4 invariants) |
| Contextual follow-up | 8 | 4 | **50.0%** | Matched (3/3 invariants) |

- **Mean Reduction (3 comparable scenarios):** **40.0%**
- **Aggregate Reduction (3 comparable scenarios):** **19 → 11 interactions (42.11%)**
- **Comparable Outcome Equivalence:** **3/3 matched** (`11/11` checked invariants across the 3 comparable scenarios; `5/5` scenario-level invariant sets passed across Scenarios 1–5; `21/21` individual checked invariants passed across all 6 benchmark entries including the planner microbenchmark).
- **Controlled Recovery (`scenario_5_controlled_recovery`):** `2` retry attempts, `1` recovered run, `0` duplicate mutations, `verification_status="passed"`, `13.0 ms` recovery execution duration (`execution_ms` / `recovery_duration_ms`), and `43.282 ms` total end-to-end scenario duration (`end_to_end_ms`) with zero-delay sleep on isolated SQLite.
- **Planner Microbenchmark:** `100` measured runs (`warmup_excluded=true`, excluding `5` warm-up iterations), **median `0.1294 ms`**, **p95 `0.1785 ms`**.

> **Mandatory Benchmark Disclosures:** These results come from a controlled synthetic SQLite fixture (`1.0 ms` deterministic compiler fixture; not live Gemini latency, not production-scale load testing, and not a human productivity study). Scenario entries use `sample_count=1`; DB round-trip savings are planner estimates. See [docs/benchmark-methodology.md](docs/benchmark-methodology.md) and [docs/engineering-evidence.md](docs/engineering-evidence.md).

---

## Engineering Quality and Testing

Verified test suites across the release cycle (recorded at their respective verification gates, not all re-executed during this documentation-only phase):

| Gate | Result | Scope & Provenance |
| --- | --- | --- |
| **Backend Pytest** | **72 passed, 3 opt-in skipped** | `ruff check .`, `ruff format --check .`, unit/API/security/diagnostic tests (`1904dd8`) |
| **Opt-in Live PG + Gemini** | **3 passed** | Live Supabase `wayfold_runtime` + live Gemini scenarios (`RUN_LIVE_PG_TESTS=1`, `RUN_LIVE_GEMINI_TESTS=1`) |
| **Runtime DB Security Smoke** | **Passed** | `python -m scripts.runtime_security_smoke_test` against `wayfold_runtime` |
| **Frontend Unit Tests** | **25 passed** | Vitest + Testing Library (`52e0ad3`) |
| **Playwright Mode A (Desktop)** | **25 passed** | Deterministic Chromium + mock auth/SQLite + `axe-core` (`52e0ad3`) |
| **Playwright Mode A (Mobile)** | **25 passed** | Pixel 7 viewport + `axe-core` (`52e0ad3`) |
| **Playwright Mode B (Live)** | **7 passed** | Live Supabase + live PostgreSQL + live Gemini (`52e0ad3`) |
| **Production Checklist** | **19/19 passed** | Manual production verification on `52e0ad3` |
| **Hosted Evaluator Scenarios** | **6/6 passed (Scenarios A–F)** | Hosted Vercel + Render Oregon with `spectov-evaluator` accounts |
| **GitHub Actions CI** | **3/3 jobs passed** | Backend, Frontend, and Deterministic Chromium E2E ([ci.yml](.github/workflows/ci.yml)) |

**Mode A vs. Mode B:** Mode A (`E2E_LIVE=0`) runs deterministically against an isolated local test server (`e2e_test_server.py`) with zero external quota usage; Mode B (`E2E_LIVE=1`) exercises real Supabase Auth, PostgreSQL RLS, and Google Gemini.

---

## Application Screenshots

*Captured from the live hosted deployment (`https://wayfold-sable.vercel.app`) using the synthetic `spectov-evaluator` dataset.*

### Operations Overview (Light & Dark Themes)
| Light Theme (`1440×900`) | Dark Theme (`1440×900`) |
| :---: | :---: |
| ![Operations Overview Light](docs/screenshots/overview-light.png) | ![Operations Overview Dark](docs/screenshots/overview-dark.png) |

### Intent Planning & Adaptive Workspaces
| Intent Plan & DAG Preview | Failure Investigation Workspace |
| :---: | :---: |
| ![Intent Plan Preview](docs/screenshots/intent-plan-preview.png) | ![Failure Investigation Workspace](docs/screenshots/workspace-failure-investigation.png) |

| Product Comparison Workspace | Mobile Responsive Overview (`390×844`) |
| :---: | :---: |
| ![Product Comparison Workspace](docs/screenshots/workspace-product-comparison.png) | ![Mobile Overview](docs/screenshots/mobile-overview.png) |

### Intelligence Studio, Impact Lab & Audit Trail
| Intelligence Studio | Impact Lab | Audit Trail |
| :---: | :---: | :---: |
| ![Intelligence Studio](docs/screenshots/intelligence-studio.png) | ![Impact Lab](docs/screenshots/impact-lab.png) | ![Audit Trail](docs/screenshots/audit-trail.png) |

---

## Repository Structure

```text
WayFold/
├── .github/workflows/ci.yml          # 3-job CI (backend, frontend, Playwright Mode A)
├── docker-compose.yml                # Local Postgres + backend + frontend stack
├── backend/
│   ├── Dockerfile                    # Non-root Python 3.13-slim production image
│   ├── requirements.in / .lock       # Pinned runtime & dev dependencies
│   ├── alembic/                      # Database schema migrations (head: 20261202_0004)
│   ├── app/
│   │   ├── api/v1/                   # FastAPI routers, deps, RBAC & RLS context
│   │   ├── core/                     # Config, PyJWT/JWKS security, logging, rate limit
│   │   ├── data/impact_evidence.json # Packaged Impact Lab evidence artifact
│   │   ├── db/                       # Async SQLAlchemy engine & session lifecycle
│   │   ├── execution/                # Executor, 17 handlers (16 + 1 fallback), recovery, composer
│   │   ├── intelligence/             # Gemini provider, pre-checks, normalization
│   │   ├── models/                   # SQLAlchemy ORM models
│   │   ├── repositories/             # Tenant-scoped SQL queries
│   │   ├── schemas/                  # Pydantic v2 contracts
│   │   ├── services/                 # Business & context resolution services
│   │   └── workflows/                # Action registry, DAG planner, optimizer, policies
│   ├── scripts/                      # seed.py, rls_policies.sql, runtime_role.sql, benchmarks
│   └── tests/                        # Pytest suite (unit, security, live PG/Gemini)
├── frontend/
│   ├── Dockerfile                    # Non-root Next.js standalone production image
│   ├── package.json / lock           # Node 24 frontend dependencies
│   ├── src/
│   │   ├── app/                      # Next.js App Router pages (13 routes)
│   │   ├── components/               # Shell, dashboard, theme switcher, shared UI
│   │   ├── features/                 # Domain views, workspace registry, Studio, Impact Lab
│   │   ├── lib/                      # Supabase SSR clients, query-policies.ts, formatters
│   │   ├── services/                 # Typed API client & SSE stream helpers
│   │   ├── stores/                   # Zustand UI preferences store
│   │   └── tests/                    # Vitest unit & cache isolation tests
│   └── e2e/                          # Playwright Mode A, Mode B (@live), and a11y specs
└── docs/
    ├── ARCHITECTURE.md               # System & security architecture reference
    ├── SUPABASE_SETUP.md             # Supabase Auth, RLS, role & seed guide
    ├── deployment.md                 # Render Oregon + Vercel + Supabase guide
    ├── benchmark-methodology.md      # Benchmark methodology & disclosures
    ├── engineering-evidence.md       # Engineering verification summary
    ├── browser-testing.md            # Playwright Mode A / Mode B guide
    └── screenshots/                  # Curated hosted application screenshots
```

---

## Local Development Setup

### Prerequisites
- Python `3.13+`, Node.js `24+`, npm, and a Supabase project (or local PostgreSQL via Docker).
- Google Gemini API key (backend-only).

### 1. Clone & Configure Environment
```bash
git clone https://github.com/notr3bel/WayFold.git
cd WayFold
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local
```

- **Required Backend (`backend/.env`):** `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_JWT_ALLOWED_ALGORITHMS` (`["ES256","RS256"]`), `GEMINI_API_KEY`, `CORS_ORIGINS` (`["http://localhost:3000"]`).
- **Production-Required (`ENVIRONMENT=production`):** `RUNTIME_DATABASE_URL` (least-privilege `wayfold_runtime` role), `ENABLE_DEMO_FAILURE_INJECTION=false`, `ENABLE_DOCS=false`.
- **Development-Only Optional:** `ENABLE_DEMO_FAILURE_INJECTION=true` (blocked in production).
- **Required Frontend (`frontend/.env.local`):** `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `NEXT_PUBLIC_API_URL` (`http://localhost:8000`).

### 2. Supabase Schema, RLS, Runtime Role & Synthetic Seed
Follow [docs/SUPABASE_SETUP.md](docs/SUPABASE_SETUP.md), then run:
```bash
cd backend
python -m venv .venv
# Activate .venv, then:
pip install -r requirements.lock -r requirements-dev.lock
alembic upgrade head
```
Apply `backend/scripts/rls_policies.sql` and `backend/scripts/runtime_role.sql` in the Supabase SQL Editor, then seed synthetic data and link Supabase Auth users:
```bash
python -m scripts.seed                 # Warning: never run --reset against live/shared data
python -m scripts.provision_demo_accounts
```

### 3. Run Locally or via Docker
```bash
# Backend (from backend/)
uvicorn app.main:app --reload --port 8000

# Frontend (from frontend/)
npm ci
npm run dev
```
Or run the containerized local stack (`cp .env.example .env` first):
```bash
docker compose up --build
```

### 4. Run Tests Locally
```bash
# Backend (from backend/)
ruff check . && ruff format --check . && pytest -q

# Frontend (from frontend/)
npx tsc --noEmit && npm run lint && npm test
```

---

## Deployment Architecture

```text
Browser ──HTTPS──▶ Vercel (frontend/, Next.js App Router)
  │                  └── Public Supabase Anon Key + NEXT_PUBLIC_API_URL
  ├──HTTPS────────▶ Supabase Auth (ES256/RS256 JWKS)
  └──HTTPS / SSE──▶ Render Oregon (backend/ Dockerfile, :8000)
                       ├── Google Gemini API (GEMINI_API_KEY)
                       └── Supabase PostgreSQL Mumbai (ap-south-1, wayfold_runtime)
```

- **Live Frontend:** `https://wayfold-sable.vercel.app`
- **Backend Health:** `https://wayfold-backend-us.onrender.com/api/v1/health`
- **Security:** `CORS_ORIGINS` restricted strictly to `["https://wayfold-sable.vercel.app"]`; `RUNTIME_DATABASE_URL` uses `wayfold_runtime`; `/docs` and fault injection are disabled in production.
- **Known Operational Limits:** Render free-tier cold starts (~30s), cross-region Oregon↔Mumbai RTT (~2.1–3.8s on uncached API calls, mitigated on repeat navigation via [query-policies.ts](frontend/src/lib/query-policies.ts)), and Supabase Session Pooler 15-client connection limit. Full guide: [docs/deployment.md](docs/deployment.md).

---

## Demonstration Guide

Evaluator credentials (`evaluator.admin@wayfold.example` and `evaluator.viewer@wayfold.example`) are provisioned in an isolated `Meridian Commerce — Evaluator` (`spectov-evaluator`) organization and supplied separately outside the repository. All demonstration data is synthetic; the evaluator dataset includes simulated future-dated transactions through December 11, 2026 to support the judging window, and time-windowed analytics exclude records outside their applicable date boundaries.

Recommended walkthrough at [wayfold-sable.vercel.app](https://wayfold-sable.vercel.app):

1. **Scenario A (Failure Investigation — `ADMIN`):** Submit `"Investigate failed transactions over the last seven days and identify affected customers."` Notice structured planning, SSE execution, PayPulse Gateway timeout evidence, and separated observed facts vs. inferred findings.
2. **Scenario B (Product Comparison — `ADMIN`):** Submit `"Compare the top three products by revenue over the last 30 days."` Notice ranked product cards, Recharts comparison bar chart, and comparative table.
3. **Scenario C (Contextual Continuation — `ADMIN`):** Submit `"Compare these same products by revenue over the last seven days."` Notice exact inherited product IDs, updated 7-day window, and context provenance badge.
4. **Scenario D (Approval-Gated Report — `ADMIN`):** Submit `"Generate a revenue report for the previous calendar month."` Notice the mandatory **Approve Plan** gate before execution, persisted report creation, and authorized CSV download.
5. **Scenario E (Permission Enforcement — `VIEWER`):** Sign out, sign in as `VIEWER`, and submit `"Generate a revenue report for the previous calendar month."` Notice fail-closed backend authorization denial (`403`).
6. **Scenario F (Supporting Pages):** Explore **Intelligence Studio (`/intelligence`)**, **Impact Lab (`/impact-lab`)**, and **Audit Trail (`/audit-trail`)**.

---

## Limitations and Future Roadmap

**Current Limitations:**
- Operates on a synthetic enterprise commerce dataset with no live payment gateway integrations.
- Supports only the 16 user-facing registered actions plus 1 internal fallback (`analyze_failures_fallback`) across 15 executable intent types (no arbitrary SQL, code execution, or external website automation).
- Relies on Google Gemini API availability and regional eligibility (Oregon US West hosting).
- Free-tier cold starts (~30s), cross-region Oregon↔Mumbai latency, and 15-client session pooler limits apply.
- No production-scale load testing or formal third-party penetration testing has been performed.

**Potential Future Improvements (Unimplemented):**
- Co-locating backend and database in the same cloud region to eliminate cross-region RTT.
- Expanding the registered action registry to additional enterprise domains.
- Multi-worker external job queues and expanded workload benchmarking.

---

## Third-Party Technology and AI Disclosure

- **AI-Assisted Intent Compiler:** Wayfold uses Google Gemini (`gemini-flash-lite-latest` via `google-genai`) solely to propose structured `CompiledIntent` JSON from natural-language objectives. All deterministic planning, DAG optimization, RBAC, PostgreSQL RLS, action execution, verification, and workspace composition logic are implemented within Wayfold.
- **Synthetic Data:** All customer, product, transaction, event, and benchmark datasets are synthetically generated (`backend/scripts/seed.py` and `backend/scripts/benchmark_impact_lab.py`).
- **AI-Assisted Development:** Antigravity and ChatGPT were used for development assistance during engineering and documentation phases.
- **Third-Party Platforms & Libraries:** Next.js, React, FastAPI, SQLAlchemy, Pydantic, TanStack Query, Zustand, Recharts, Tailwind CSS, Supabase (Auth & PostgreSQL), Vercel, Render, and Playwright.

---

## Author and Hackathon Information

- **Author:** Harshath R (Individual Project)
- **Hackathon:** SpectoV SNH26
- **Track:** Web Development
- **Problem Statement:** 05 — WebIntentOS
- **Project:** Wayfold
