# Wayfold

**A shorter way to everything.**  
Official Problem Statement: **WebIntentOS — Intent-Based Web Navigation** (SpectoV SNH26)

---

## Milestone 2 Scope (Intent Intelligence & Workflow Planning)

Milestone 2 adds the semantic intent compiler, typed action registry, deterministic DAG planner, optimizer, and interactive workflow preview:

- **Gemini Intent Compiler**: Async `google-genai` integration (`gemini-flash-lite-latest` by default) compiling natural-language objectives into strict Pydantic v2 `CompiledIntent` schemas with bounded timeouts, retries, concurrency limits, and a deterministic `FakeIntentProvider` for tests.
- **Deterministic Normalization & Clarification**: UTC relative-date resolution, gateway/method alias normalization, bounded tenant-scoped entity resolution, and user/org-isolated clarification flows.
- **Typed Action Registry & Fail-Closed RBAC**: 16 registered capabilities (`execution_enabled=False` in Milestone 2) validated against PostgreSQL `organization_memberships`.
- **DAG Planner & Optimizer**: Kahn's topological sort (`O(V log V + E)`), parallel wave grouping, duplicate read-only action elimination, and PostgreSQL persistence (`workflow_runs`, `workflow_steps`, `audit_logs`).
- **Frontend Intent Workspace**: Interactive `IntentCommandBar` (`Ctrl+K`), `WorkflowPlanPreview`, accessible DAG / Ordered List toggle, and live `Workflows` history page.

> **Not in Milestone 2:** Workflow execution engine, adaptive result workspace, payment gateway mutations, or refund execution (reserved for Milestones 3 & 4).

---

## Milestone 3 Scope (Secure Workflow Execution, Authorization & State Verification)

Milestone 3 transforms Wayfold from a workflow planning system into a functional, verified workflow execution engine:

- **Execution Pipeline**: `Persisted Plan -> Execution Authorization -> Plan Integrity (SHA-256 Digest & TTL) -> O(V log V + E) DAG Scheduler -> Registered Action Handler -> Typed Pydantic Artifact -> Result & Persisted-State Verification -> Execution Persistence -> Structured Response`.
- **16 Registered Action Handlers**: All 16 capabilities (`query_transactions`, `get_transaction_details`, `analyze_failures`, `compare_gateways`, `get_affected_customers`, `query_customers`, `get_customer_details`, `analyze_customer_activity`, `query_products`, `rank_products`, `compare_products`, `calculate_revenue`, `get_revenue_trend`, `generate_report`, `export_report`, `compose_workspace`) execute real parameterized queries against PostgreSQL.
- **Evidence-Based Failure Analysis**: `analyze_failures` aggregates failure rates, gateway breakdowns, temporal buckets, and `transaction_events` to surface the seeded PayPulse Gateway incident while separating `observed_facts` from `inferred_findings`.
- **Approval Gates & Atomic Claim**: Mutating actions (`generate_report`) require explicit approval (`POST /api/v1/workflows/{id}/approve`) before execution; atomic conditional `UPDATE` prevents duplicate/concurrent execution; `generate_report` enforces `(organization_id, idempotency_key)` uniqueness.
- **Bounded Concurrency & Session Isolation**: Independent read-only DAG branches execute with `EXECUTION_MAX_CONCURRENCY=3` using isolated `AsyncSession` instances with per-transaction `set_rls_tenant_context` for `wayfold_runtime`.
- **Execution APIs**: `POST /api/v1/workflows/{id}/execute`, `GET /api/v1/workflows/{id}/execution`, `GET /api/v1/workflows/{id}/results`, `POST /api/v1/workflows/{id}/approve`, `POST /api/v1/workflows/{id}/reject`.
- **Database Migration & Grants**: Run `alembic upgrade head` (`20261202_0003`), then re-apply `backend/scripts/rls_policies.sql` and `backend/scripts/runtime_role.sql` as database administrator.
- **Known Limitations**: Server restarts mid-execution do not automatically resume in-flight `running` workflows (reserved for Milestone 5 recovery/reconciliation); refund execution is intentionally excluded.

---

## Milestone 4 Scope (Intent-Adaptive Workspace Engine & Real-Time Visualization)

Milestone 4 transforms Wayfold into an intent-adaptive operational workspace driven by typed, allowlisted composition contracts:

- **Typed Workspace Contract v2.0 (`compose_workspace`)**: Deterministically composes `WorkspaceCompositionResult` (`schema_version="2.0"`) in `O(K)` time with intent-specific `layout_variant`s (`investigation`, `comparison`, `report`, `search`, `customer_analysis`, `product_analysis`, `revenue_analysis`, `compound_objective`), bounded `sections` (`<= 12`), allowlisted `component_type`s, `layout_span` hints, and role-filtered `contextual_actions`.
- **Authenticated Fetch-Based SSE Streaming**: `POST /api/v1/workflows/{id}/execute/stream` streams real execution events (`workflow.accepted`, `workflow.started`, `step.started`, `step.completed`, `step.failed`, `step.skipped`, `workflow.execution_completed`) over `fetch` with `Authorization: Bearer` headers (never placing tokens in URLs), bounded `asyncio.Queue(maxsize=64)`, 10s heartbeats, and disconnect cleanup.
- **Dedicated Persistent Workspace Route (`/workflows/[id]`)**: `GET /api/v1/workflows/{id}/workspace` returns the persisted v2.0 contract (or deterministically reconstructs it from persisted `WorkflowStep` artifacts without re-execution or extra Gemini calls) so completed workspaces survive browser refresh and history restoration.
- **Trusted Frontend Component Registry**: `O(1)` `WORKSPACE_COMPONENT_REGISTRY` mapping allowlisted component types to Porcelain & Petrol React + Recharts components with safe fallback for unknown types, secondary `ExecutionInspector`, and permission-gated contextual follow-up actions.

---

## Architecture

Wayfold follows a **modular monolith** architecture:

- **Frontend (`frontend/`)**: Next.js 15 App Router, TypeScript (`strict: true`), Tailwind CSS, Porcelain & Petrol design system (`Manrope`, `IBM Plex Sans`, `IBM Plex Mono`), TanStack Query for server state, Zustand for minimal client UI state, React Hook Form + Zod for form validation, and Recharts for financial telemetry.
- **Backend (`backend/`)**: FastAPI, Pydantic v2, SQLAlchemy 2.x (async), `asyncpg`, Alembic, `PyJWT[crypto]`, and `structlog`. Business logic is separated into `api -> services -> repositories -> models`.
- **Database & Auth**: Supabase PostgreSQL + Supabase Auth.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for detailed architectural decisions, trade-offs, and Milestone 2 integration points.

---

## Repository Structure

```text
WayFold/
├── .github/workflows/ci.yml    # CI pipeline (lint, typecheck, test, build, audit)
├── .env.example                # Root reference environment variables
├── docker-compose.yml          # Local Postgres + Backend + Frontend stack
├── docs/
│   ├── ARCHITECTURE.md         # Engineering decisions & Milestone 2 integration
│   └── SUPABASE_SETUP.md       # Supabase Auth, RLS, and demo account guide
├── backend/
│   ├── alembic/                # Canonical schema migrations
│   ├── app/
│   │   ├── api/v1/             # Versioned REST endpoints & auth dependencies
│   │   ├── core/               # Config, logging, JWT/RBAC security, rate limiter
│   │   ├── db/                 # Declarative Base & async session management
│   │   ├── middleware/         # Correlation IDs, body limits, security headers
│   │   ├── models/             # SQLAlchemy 2.x ORM models (12 tables)
│   │   ├── repositories/       # Tenant-isolated SQL queries & aggregations
│   │   ├── schemas/            # Pydantic v2 request/response contracts
│   │   ├── services/           # Business logic & CSV formula sanitization
│   │   └── main.py             # FastAPI application factory
│   ├── scripts/
│   │   ├── rls_policies.sql    # Supabase RLS & auth.users FK setup
│   │   └── seed.py             # Deterministic 5,000-transaction seeder
│   ├── tests/                  # Pytest async API & security test suite
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── requirements.lock
│   └── requirements-dev.lock
└── frontend/
    ├── src/
    │   ├── app/                # Next.js App Router pages & layouts
    │   ├── components/         # ui/, layout/, dashboard/, shared/
    │   ├── features/           # auth/, transactions/, customers/, products/, reports/
    │   ├── hooks/              # TanStack Query & debounce hooks
    │   ├── lib/                # Supabase SSR clients, formatting, utils
    │   ├── services/           # Typed API client & workspace service
    │   ├── stores/             # Zustand UI state
    │   ├── types/              # TypeScript API contracts
    │   └── tests/              # Vitest + Testing Library suite
    ├── Dockerfile
    ├── package.json
    └── package-lock.json
```

---

## Prerequisites

- **Node.js** 22+ / 24+ and **npm** 10+
- **Python** 3.12 or 3.13
- **PostgreSQL** 15+ (or a **Supabase** project)
- **Docker** (optional, for containerized execution)

---

## Environment Variables

Copy the example files and populate real values (never commit `.env` or `.env.local`):

- Backend: `cp backend/.env.example backend/.env`
- Frontend: `cp frontend/.env.example frontend/.env.local`

Required variables:

| Variable | Side | Description |
|---|---|---|
| `DATABASE_URL` | Backend | `postgresql+asyncpg://<user>:<pass>@<host>:5432/<db>` |
| `SUPABASE_URL` | Backend | Supabase project URL (`https://<ref>.supabase.co`) |
| `SUPABASE_JWT_SECRET` | Backend | Supabase JWT secret (for HS256) or `SUPABASE_JWKS_URL` |
| `CORS_ORIGINS` | Backend | JSON list of allowed frontend origins (e.g. `["http://localhost:3000"]`) |
| `NEXT_PUBLIC_SUPABASE_URL` | Frontend | Supabase project URL |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Frontend | Supabase public anon key |
| `NEXT_PUBLIC_API_URL` | Frontend | Backend API base URL (`http://localhost:8000`) |
| `GEMINI_API_KEY` | Backend | Google Gemini API key (never exposed to frontend) |
| `GEMINI_MODEL` | Backend | Gemini model ID (default: `gemini-flash-lite-latest`) |

---

## Setup, Migrations, Seeding & Demo Accounts

1. **Supabase Setup & Demo Account Creation**: Follow [docs/SUPABASE_SETUP.md](docs/SUPABASE_SETUP.md).
2. **Backend Installation & Migrations**:
   ```bash
   cd backend
   python -m venv .venv
   # Activate venv, then:
   pip install -r requirements.lock -r requirements-dev.lock
   alembic upgrade head
   python -m scripts.seed
   ```
   To reset and reseed in development only:
   ```bash
   python -m scripts.seed --reset
   ```
3. **Frontend Installation**:
   ```bash
   cd frontend
   npm install
   ```

---

## Local Development Commands

**Backend:**
```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend
npm run dev
```

**Docker Compose:**
```bash
docker compose up --build
```

---

## Testing & Quality Checks

**Backend:**
```bash
cd backend
ruff check .
ruff format --check .
pytest -v
RUN_LIVE_GEMINI_TESTS=1 pytest tests/test_live_gemini.py -v   # Opt-in live Gemini check
python -m scripts.benchmark_planner
python -m scripts.pg_smoke_test
pip-audit -r requirements.lock
```

**Frontend:**
```bash
cd frontend
npx tsc --noEmit
npm run lint
npm test
npm run build
npm audit --audit-level=high
```

---

## Security Architecture

- **Authentication**: Supabase Auth SSR cookies on the frontend; independent JWT signature, expiration (`exp`), issuer (`iss`), and audience (`aud`) verification on the backend.
- **Authorization & Tenant Isolation**: Authoritative role and `organization_id` are resolved from PostgreSQL (`organization_memberships`) on every request—frontend-provided role values are never trusted. Every SQL query filters by `organization_id`, backed by composite foreign keys and Supabase RLS policies.
- **Data Integrity**: Monetary amounts are stored and computed in integer minor currency units (`*_cents`)—zero floating-point arithmetic.
- **Export & API Hardening**: CSV exports neutralize spreadsheet formula injection (`=`, `+`, `-`, `@`, `\t`, `\r`). OpenAPI docs (`/docs`, `/redoc`, `/openapi.json`) are enabled only when `ENVIRONMENT` is `development` or `test` (disabled in `production`).
- **Rate Limiting**: Process-local sliding-window in-memory rate limiter (`InMemoryRateLimiter`). For multi-instance production deployments, replace with a shared store or API gateway rate limiting.

---

## Known Limitations (Milestone 1)

- Rate limiting is in-memory per backend worker instance.
- `Workflows` and `Audit Trail` pages display Milestone 1 empty states; AI intent compilation and execution belong to Milestone 2.
- Public self-registration is disabled; organization onboarding and demo accounts are provisioned by an administrator via Supabase Auth + SQL membership assignment.
