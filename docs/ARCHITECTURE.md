# Wayfold System Architecture & Engineering Decisions

This document describes the implemented architecture of **Wayfold Operations OS** across its Next.js App Router frontend, FastAPI modular monolith backend, Supabase Auth & PostgreSQL RLS data plane, and Google Gemini structured intent compiler.

---

## 1. High-Level System Architecture

```mermaid
flowchart LR
  User["Browser (Next.js 16 App Router)"] -->|"HTTPS / Supabase Auth"| SupaAuth["Supabase Auth (ES256 / RS256 JWKS)"]
  User -->|"Bearer JWT + REST / Fetch SSE"| FastAPI["FastAPI Modular Monolith (/api/v1)"]

  subgraph SecurityBoundary["Security, Rate Limiting & Tenant Context"]
    FastAPI --> MW["RequestContextMiddleware + RateLimitMiddleware"]
    MW --> JWT["verify_supabase_jwt (PyJWT + JWKS)"]
    JWT --> Ctx["get_current_context (DB Role + Org)"]
    Ctx --> RLS["Transaction-Scoped RLS (set_config)"]
  end

  subgraph ControlPlane["AI Compilation vs Deterministic Control Plane"]
    Ctx --> Compiler["IntentCompiler (Gemini JSON Only)"]
    Compiler -->|"CompiledIntent"| Normalizer["IntentNormalizer + ContextResolver"]
    Normalizer --> Planner["DeterministicWorkflowPlanner + Optimizer + PolicyEngine"]
  end

  subgraph ExecutionPlane["Execution, Verification & Persistence"]
    Planner --> Executor["WorkflowExecutor (17 Handlers: 16 Primary + 1 Fallback)"]
    Executor --> Verifier["Outcome Verifier & Recovery Policies"]
    Verifier --> Composer["Adaptive Workspace Composer (v2.0)"]
    Executor -->|"wayfold_runtime (Least-Privilege)"| PG["PostgreSQL 17 (13 RLS Tables + Audit Logs)"]
    Composer -->|"SSE / JSON / CSV"| User
  end
```

### Architectural Separation of Concerns
- **AI as Structured Parser Only**: `GeminiIntentProvider` (`backend/app/intelligence/gemini_provider.py`, using `gemini-flash-lite-latest` via `google-genai`) receives only the user's objective text and constrained system instructions (`backend/app/intelligence/prompts.py`). It never receives database credentials, JWTs, tenant IDs, or operational rows, and never generates SQL or executable code.
- **Deterministic Control & Execution Plane**: All normalization, UTC date resolution, entity lookup, RBAC policy evaluation, DAG construction, optimization, execution leasing, outcome verification, and workspace composition run in deterministic Python code.

---

## 2. Intent Compilation, Normalization & Context Resolution

1. **Pre-Check Screening (`backend/app/intelligence/compiler.py`)**: `IntentCompiler.compile_and_normalize()` evaluates deterministic `DISALLOWED_OBJECTIVE_PATTERNS` before calling Gemini, blocking destructive SQL/database operations, refunds/chargebacks, role escalation attempts, credential/system-prompt probes, and arbitrary code execution.
2. **Structured Schema (`backend/app/schemas/intent.py`)**: `IntentType` defines **17 total enum values**: **15 executable domain and compound intents** (`TRANSACTION_SEARCH`, `TRANSACTION_INSPECTION`, `FAILURE_INVESTIGATION`, `GATEWAY_COMPARISON`, `CUSTOMER_SEARCH`, `CUSTOMER_INSPECTION`, `CUSTOMER_ACTIVITY_ANALYSIS`, `PRODUCT_SEARCH`, `PRODUCT_RANKING`, `PRODUCT_COMPARISON`, `REVENUE_ANALYSIS`, `REVENUE_TREND`, `REPORT_GENERATION`, `REPORT_EXPORT`, `COMPOUND_ANALYSIS`) plus **2 non-executable control/terminal states** (`CLARIFICATION_REQUIRED`, `UNSUPPORTED`). `CompiledIntent` and `NormalizedIntent` enforce `extra="forbid"`.
3. **Deterministic Normalization (`backend/app/intelligence/normalization.py`)**: `IntentNormalizer` enforces UTC bounds (`MAX_DATE_RANGE_DAYS`), resolves gateway and payment-method aliases (`GATEWAY_ALIASES`, `PAYMENT_METHOD_ALIASES`), resolves tenant-scoped `Customer`/`Product` entities, and raises bounded clarification prompts when parameters are ambiguous (`ClarificationStore` bounded to `1000` entries and `900s` TTL keyed by `(token, user_id, organization_id)`).
4. **Contextual Intelligence (`backend/app/intelligence/context_resolver.py`)**: `load_trusted_source_context()` and `apply_source_context()` inherit validated UTC reporting windows and up to `_MAX_INHERITED_PRODUCTS = 10` verified product IDs from completed or partially completed parent workflows. Explicit dates in a follow-up objective override inherited windows, and every resolved field records `ContextProvenanceItem` (`explicit`, `inherited`, or `default`).

---

## 3. Deterministic DAG Planning, Optimization & Action Registry

- **Action Registry (`backend/app/workflows/registry.py` & `backend/app/execution/handlers.py`)**: Registers **17 `ActionDefinition` entries** mapped 1:1 to **17 allowlisted Python handlers** in `ACTION_HANDLERS`:
  - **16 primary user-facing actions**: `query_transactions`, `get_transaction_details`, `analyze_failures`, `compare_gateways`, `get_affected_customers`, `query_customers`, `get_customer_details`, `analyze_customer_activity`, `query_products`, `rank_products`, `compare_products`, `calculate_revenue`, `get_revenue_trend`, `generate_report`, `export_report`, `compose_workspace`.
  - **1 internal fallback handler**: `analyze_failures_fallback` (invoked automatically when primary `analyze_failures` event corroboration fails and fallback is permitted).
- **DAG Validation (`backend/app/workflows/graph.py`)**: `validate_and_toposort()` validates adjacency lists using Kahn's algorithm with a `heapq` min-heap for deterministic tie-breaking in $O(V \log V + E)$ time and $O(V + E)$ space (bounded by `max_steps=12`, `max_edges=32`). Cycles, self-dependencies, unknown actions, duplicate step keys, and artifact mismatches are rejected.
- **Deterministic Optimization (`backend/app/workflows/optimizer.py`)**: `WorkflowOptimizer.optimize()` deduplicates identical read-only steps sharing `(action_id, canonical_parameters)` and remaps downstream dependencies. Non-read-only steps and approval boundaries are never merged or bypassed.
- **Presentation Sink**: `DeterministicWorkflowPlanner` (`backend/app/workflows/planner.py`) attaches `compose_workspace` (`step_key="compose_view"`) as the terminal sink depending on upstream leaf steps.

---

## 4. Execution Engine, Integrity, Recovery & Adaptive Workspaces

- **Bounded Parallel Waves (`backend/app/execution/executor.py`)**: `WorkflowExecutor` executes topologically grouped stages concurrently up to `EXECUTION_MAX_CONCURRENCY=3`, with `ACTION_TIMEOUT_SECONDS=10.0` per step and `WORKFLOW_EXECUTION_TIMEOUT_SECONDS=30.0` per workflow.
- **Plan Integrity & Approval Gate (`backend/app/execution/integrity.py`, `backend/app/workflows/policies.py`)**: Every persisted `WorkflowRun` stores a canonical SHA-256 `plan_digest` and expiration TTL. Workflows containing mutating actions (`generate_report`) enter `awaiting_approval` until explicitly approved via `POST /api/v1/workflows/{id}/approve` by a permitted non-`VIEWER` role.
- **Atomic Lease Fencing (`backend/app/execution/execution_claims.py`)**: `claim_workflow_execution()`, `renew_execution_lease()`, and `verify_claim_ownership()` enforce single-owner execution via conditional `UPDATE`, `execution_generation` fencing, and `EXECUTION_LEASE_SECONDS=45` (plus `SELECT ... FOR UPDATE` on PostgreSQL commits).
- **Failure Classification, Retries & Checkpoints (`failure_classifier.py`, `recovery_policies.py`, `checkpoints.py`)**: `classify_exception()` maps errors across 13 `FailureCategory` values (5 retryable transient categories). `RetryPolicy` applies bounded exponential backoff (`RETRY_MAX_ATTEMPTS=3`) only to read-only or `idempotent=True` actions. `POST /api/v1/workflows/{id}/resume` validates permissions, approvals, `params_digest`, and checkpoint freshness (`CHECKPOINT_FRESHNESS_SECONDS=3600` for read-only steps; verified mutations are always reused).
- **Outcome Verification (`backend/app/execution/verifier.py`)**: `verify_action_output()` validates typed artifact schemas, filter bounds, tenant ownership, ranking monotonicity, monetary reconciliation (`net == gross - refunded` in integer minor units `*_cents`), persisted `Report` existence, and workspace references.
- **Adaptive Workspace Composer (`backend/app/execution/workspace_composer.py`, `frontend/src/features/workspace/component-registry.tsx`)**: Builds a deterministic `v2.0` `WorkspaceCompositionResult` rendered by **24** allowlisted `component_type` keys mapped to **14** React + Recharts components, with role-filtered contextual follow-up actions (capped at 4). Completed workspaces restore from persisted `WorkflowStep` artifacts via `GET /api/v1/workflows/{id}/workspace` without re-running actions or calling Gemini.

---

## 5. Security & Tenant Isolation

- **Authentication (`backend/app/core/security.py`)**: `verify_supabase_jwt()` validates Supabase Bearer JWTs via `PyJWKClient` (`ES256`/`RS256` default; `HS256` only when explicitly allowlisted), enforcing `sub`, `exp`, `aud` (`authenticated`), and `iss` (`{SUPABASE_URL}/auth/v1`).
- **Authoritative DB RBAC (`backend/app/api/v1/deps.py`, `backend/app/workflows/policies.py`)**: `get_current_context()` resolves `OrgRole` (`ADMIN`, `OPERATOR`, `ANALYST`, `VIEWER`) from `organization_memberships` in PostgreSQL on every request. Backend `PolicyEngine` and `Executor` re-validate permissions independently of UI visibility.
- **PostgreSQL RLS & Least-Privilege Runtime Role (`backend/scripts/rls_policies.sql`, `runtime_role_bootstrap.sql`, `runtime_role.sql`)**:
  - RLS is enabled on all **13** PostgreSQL tables (`12` application tables — `organizations`, `profiles`, `organization_memberships`, `customers`, `products`, `transactions`, `transaction_items`, `transaction_events`, `reports`, `workflow_runs`, `workflow_steps`, `audit_logs` — plus `alembic_version`, which has RLS enabled with no policies or grants for `authenticated`/`anon`/`wayfold_runtime`), scoped via transaction-local `set_config('app.current_user_id', ..., true)` and `set_config('app.current_organization_id', ..., true)`.
  - Production requires `RUNTIME_DATABASE_URL` connected as `wayfold_runtime` (`LOGIN`, `NOINHERIT`, `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOBYPASSRLS`, `NOREPLICATION`). `audit_logs` permits `SELECT`/`INSERT` only (no `UPDATE`/`DELETE`).
- **API & Frontend Hardening**:
  - `RateLimitMiddleware` (`120` general / `30` sensitive requests per `60s` sliding window by `request.client.host`).
  - `RequestContextMiddleware` (`MAX_REQUEST_BODY_BYTES=1_048_576`, `X-Correlation-ID`, `nosniff`, `DENY`, `Referrer-Policy`, `Permissions-Policy`).
  - Strict `CORS_ORIGINS` (wildcards rejected at startup), CSV formula-injection neutralization (`sanitize_csv_cell()`), `ENABLE_DOCS=false` and `ENABLE_DEMO_FAILURE_INJECTION=false` enforced in production.
  - Frontend `QueryClient` clears cached data on `SIGNED_OUT`, `USER_UPDATED`, user identity change, or organization/role switch (`frontend/src/components/shared/providers.tsx`, `frontend/src/components/layout/app-shell.tsx`).
