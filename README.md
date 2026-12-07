<div align="center">
  <img src="docs/assets/wayfold-logo.svg" alt="Wayfold Operations OS Logo" width="56" height="56" />
  <h1>Wayfold — Wayfold Operations OS</h1>
  <p><strong>A shorter way to everything.</strong><br />
  <em>Express your goal. Let the web find the way.</em></p>

  <p>
    <a href="https://github.com/notr3bel/WayFold/actions/workflows/ci.yml"><img src="https://github.com/notr3bel/WayFold/actions/workflows/ci.yml/badge.svg" alt="CI Status" /></a>
    <a href="frontend/package.json"><img src="https://img.shields.io/badge/Next.js-16.4.6-173E43?style=flat-square" alt="Next.js 16.4.6" /></a>
    <a href="backend/requirements.lock"><img src="https://img.shields.io/badge/FastAPI-0.165.0-39777D?style=flat-square" alt="FastAPI 0.165.0" /></a>
    <a href="docs/SUPABASE_SETUP.md"><img src="https://img.shields.io/badge/Supabase-Auth%20%2B%20PostgreSQL%20RLS-173E43?style=flat-square" alt="Supabase Auth and RLS" /></a>
    <a href="backend/app/intelligence/gemini_provider.py"><img src="https://img.shields.io/badge/Gemini-Structured%20Intent%20Compiler-C36C48?style=flat-square" alt="Gemini Structured Intent Compiler" /></a>
  </p>

  <p>
    <strong>SpectoV SNH26 Hackathon</strong> · <strong>Project ID:</strong> <code>SNH-WD-05</code> · <strong>Track:</strong> Web Development · <strong>Challenge:</strong> WebIntentOS · <strong>Participation:</strong> Individual
  </p>

  <p>
    <a href="https://wayfold-sable.vercel.app"><strong>Live Application</strong></a> ·
    <a href="https://wayfold-backend-us.onrender.com/api/v1/health"><strong>Backend Health</strong></a> ·
    <a href="docs/ARCHITECTURE.md"><strong>Architecture</strong></a> ·
    <a href="docs/evaluator-guide.md"><strong>Evaluator Guide</strong></a> ·
    <a href="docs/engineering-evidence.md"><strong>Engineering Evidence</strong></a> ·
    <a href="docs/deployment.md"><strong>Deployment</strong></a>
  </p>
</div>

> **Brand Identity — Porcelain & Petrol:** Deep Petrol (`#173E43`), Muted Teal (`#39777D`), Warm Ivory / Porcelain (`#F5F4EF`), Restrained Terracotta (`#C36C48`).

---

## Table of Contents

- [A. Project Overview](#a-project-overview)
- [B. Problem Statement](#b-problem-statement)
- [C. The Wayfold Approach](#c-the-wayfold-approach)
- [D. Application Experience](#d-application-experience)
- [E. Core Capabilities](#e-core-capabilities)
- [F. System Architecture](#f-system-architecture)
- [G. Workflow Execution Example](#g-workflow-execution-example)
- [H. Engineering Decisions and Algorithms](#h-engineering-decisions-and-algorithms)
- [I. Security Architecture](#i-security-architecture)
- [J. Impact and Benchmark Evidence](#j-impact-and-benchmark-evidence)
- [K. Technology Stack](#k-technology-stack)
- [L. Repository Structure](#l-repository-structure)
- [M. Getting Started](#m-getting-started)
- [N. Testing and Engineering Verification](#n-testing-and-engineering-verification)
- [O. Deployment](#o-deployment)
- [P. Evaluator Guide](#p-evaluator-guide)
- [Q. Limitations and Future Scope](#q-limitations-and-future-scope)
- [R. Third-Party Technologies and AI Assistance](#r-third-party-technologies-and-ai-assistance)

---

## A. Project Overview

**Wayfold Operations OS** is an intent-native enterprise operations web application built for **SpectoV SNH26 (Project ID: `SNH-WD-05`, Track: Web Development, Challenge: WebIntentOS)**. It converts natural-language operational objectives into permission-validated, dependency-ordered workflows and task-specific adaptive workspaces.

Wayfold separates **semantic intent extraction** from **deterministic application control**:

- **Structured Compilation, Not Free-Form Chat:** Natural-language objectives compile into strict Pydantic `CompiledIntent` schemas (`extra="forbid"`), not conversational prose.
- **Deterministic Execution, Not Agentic Guesswork:** Gemini never holds database credentials, never generates SQL, and never runs arbitrary code. Backend Python code owns planning, RBAC, PostgreSQL Row-Level Security (RLS), human approval gates, and outcome verification.
- **Domain-Scoped Operations:** Wayfold operates on a synthetic enterprise commerce and payment settlement domain rather than automating arbitrary external websites.

---

## B. Problem Statement

Conventional enterprise web applications are **navigation-first**: users must know where data lives, translate their business goal into manual page transitions, apply repeated filters, cross-reference tables, and trigger exports step by step.

For **WebIntentOS (`SNH-WD-05`)**, this creates three concrete friction points:

1. **Fragmented Multi-Page Workflows:** Investigating payment failures or comparing product performance requires jumping across overview dashboards, transaction ledgers, customer lists, product catalogs, and report builders.
2. **Repetitive Manual Construction:** Analysts repeatedly rebuild the same date windows, gateway filters, and sort orders across screens.
3. **Authorization & Governance Overhead:** Enterprise teams need strict role boundaries (`ADMIN`, `OPERATOR`, `ANALYST`, `VIEWER`) and explicit human sign-off before mutating or exporting persisted records.

**Target Users:** Operations teams, business analysts, enterprise administrators, and authorized decision-makers.

---

## C. The Wayfold Approach

Wayfold replaces manual route discovery with a deterministic **intent-to-workspace pipeline**:

```text
Human Objective → Intent Compilation → Deterministic Planning → Authorization → Execution → Verification → Adaptive Workspace
```

Instead of forcing a user to discover pages and stitch filters together, Wayfold compiles the objective, validates tenant permissions, constructs an optimized directed acyclic graph (DAG) of allowlisted actions, executes independent branches concurrently, verifies outputs, and composes a dedicated workspace for the task.

| Dimension | Conventional Navigation-First App | Wayfold Intent-Native OS |
| --- | --- | --- |
| **Entry Point** | Multi-page sidebar & filter forms | Objective-first **Intent Canvas** (`/intent`) + `Ctrl+K` / `Cmd+K` |
| **Workflow Construction** | Manual page transitions & repeated filters | Deterministic DAG built from validated `CompiledIntent` |
| **Authorization** | UI-hidden buttons + endpoint checks | Fail-closed action-level RBAC + PostgreSQL RLS + approval gates |
| **Follow-Up Analysis** | Re-enter entity IDs & dates on new pages | Contextual continuation inheriting verified IDs & provenance |
| **Output Surface** | Static generic tables | Versioned `v2.0` Adaptive Workspace composed for the objective |

### WebIntentOS Problem Statement Traceability

| WebIntentOS Requirement | Implemented Capability in Wayfold |
| --- | --- |
| Natural-language objective interpretation | `GeminiIntentProvider` (`gemini-flash-lite-latest`) compiles objectives into strict `CompiledIntent` (`extra="forbid"`) after deterministic pre-screening |
| Executable application actions | 17 allowlisted handlers in `DEFAULT_ACTION_REGISTRY` / `ACTION_HANDLERS` mapped 1:1 to backend Python functions (domain-scoped, no arbitrary web automation) |
| Permission validation | Database-authoritative `OrgRole` (`ADMIN`, `OPERATOR`, `ANALYST`, `VIEWER`) enforced by `PolicyEngine`, `WorkflowExecutor`, and PostgreSQL RLS |
| Valid workflow construction | `DeterministicWorkflowPlanner` + `validate_and_toposort()` enforce cycle-free, artifact-consistent DAGs ($O(V \log V + E)$) |
| Safe workflow optimization | `WorkflowOptimizer` deduplicates identical read-only steps and remaps dependencies without removing mutations or approval gates (local deterministic optimization) |
| Clarification | `IntentNormalizer` + `ClarificationStore` detect missing/ambiguous parameters (`ranking_metric`, `report_type`, `customer_id`, `product_id`, dates) and return structured choices |
| Execution verification | `verify_action_output()` validates output schemas, tenant ownership, integer-cent monetary reconciliation, and persisted artifacts |
| Failure recovery | Bounded retries (`RETRY_MAX_ATTEMPTS=3`), registered fallbacks (`analyze_failures_fallback`), atomic lease fencing, and checkpoint-based `POST .../resume` |
| Auditability | Append-only `audit_logs` (`SELECT`/`INSERT` only for `wayfold_runtime`) with outcome filtering and pagination |
| Contextual continuation | `ContextResolver` inherits verified UTC periods and up to 10 `product_ids` from authorized parent workflows with explicit-override precedence |
| Adaptive user interfaces | `compose_workspace_contract()` builds `v2.0` layouts rendered by 24 allowlisted `component_type` keys and 14 React + Recharts components |

---

## D. Application Experience

Wayfold combines an intent-first entry flow with full operational visibility:

- **The Fold (`/`):** Public landing page introducing Wayfold's intent-native model and execution spine.
- **Intent Canvas (`/intent`):** Objective-first authenticated workspace with objective composer, role-aware starters, DAG plan preview, live Fetch SSE execution stream, and recent workflow restoration.
- **Operations Overview (`/overview`):** Traditional KPI metrics, reporting-period controls, revenue/status charts, operational alerts, and a direct **Open Intent Canvas** action.
- **Adaptive Workspaces (`/workflows/[id]`):** Task-specific `v2.0` layouts (Failure Investigation, Product Comparison, Revenue Report, Search, Customer/Product Analysis, Compound Objectives) rendered via **24** allowlisted `component_type` keys mapped to **14** React + Recharts components.
- **Contextual Continuation:** Follow-up objectives inherit verified entity IDs (up to `10` products) and prior UTC windows while allowing explicit overrides.
- **Intelligence Studio (`/intelligence`):** 4-tab transparency console (Engine Overview, Intent Playground, Capability Explorer, Execution & Recovery).
- **Impact Lab (`/impact-lab`):** Reproducible synthetic benchmark evidence paired with separated live tenant telemetry.
- **Workflows (`/workflows`) & Audit Trail (`/audit-trail`):** Persisted workflow history restoration (without re-execution) and filterable append-only audit logs.
- **Role-Aware, Themed & Responsive:** Enforces `ADMIN`, `OPERATOR`, `ANALYST`, and `VIEWER` boundaries across Light and Dark themes (`Porcelain & Petrol`) and desktop/mobile viewports.

### Curated Application Screenshots

*The first two screenshots (`The Fold` and `ADMIN Intent Canvas`) are owner-provided captures from the live hosted deployment (`https://wayfold-sable.vercel.app`). The remaining six showcase screenshots are fresh Deterministic Mode A captures (`1920×1080` desktop, `390×844` mobile) against the final frozen build. See [docs/screenshot-manifest.md](docs/screenshot-manifest.md) for the complete 18-screenshot manifest and supporting gallery.*

| The Fold Public Landing Page *(Hosted)* | ADMIN Intent Canvas *(Hosted)* |
| :---: | :---: |
| ![The Fold public landing page](docs/screenshots/landing-the-fold.png) | ![ADMIN Intent Canvas](docs/screenshots/intent-canvas-admin.png) |

| Workflow Plan & Parallel DAG *(Mode A)* | Failure Investigation Workspace *(Mode A)* |
| :---: | :---: |
| ![Generated workflow DAG preview](docs/screenshots/intent-plan-preview.png) | ![Failure investigation adaptive workspace](docs/screenshots/workspace-failure-investigation.png) |

| Contextual Continuation *(Mode A)* | VIEWER Permission Denial *(Mode A)* |
| :---: | :---: |
| ![Contextual continuation with inherited product set](docs/screenshots/contextual-continuation.png) | ![VIEWER fail-closed permission denial](docs/screenshots/viewer-permission-denial.png) |

| Impact Lab *(Mode A)* | Mobile Intent Canvas (`390×844`, *Mode A*) |
| :---: | :---: |
| ![Impact Lab benchmark evidence](docs/screenshots/impact-lab.png) | ![Mobile Intent Canvas responsive layout](docs/screenshots/mobile-intent-canvas.png) |

---

## E. Core Capabilities

- **AI-Assisted Structured Intent Compilation:** `GeminiIntentProvider` (`gemini-flash-lite-latest` via `google-genai`) emits strict `CompiledIntent` JSON (`temperature=0.0`, `extra="forbid"`) after deterministic pre-check screening.
- **Intent Normalization & Parameter Validation:** `IntentNormalizer` resolves UTC date bounds (`MAX_DATE_RANGE_DAYS`), gateway/payment aliases, tenant-scoped `Customer`/`Product` entities, and bounded clarification tokens (`ClarificationStore`).
- **17 Registered Action Handlers across 15 Executable Intents:** `DEFAULT_ACTION_REGISTRY` and `ACTION_HANDLERS` maintain 1:1 parity across **17 registered handlers** — **16** primary user-facing actions (`query_transactions`, `get_transaction_details`, `analyze_failures`, `compare_gateways`, `get_affected_customers`, `query_customers`, `get_customer_details`, `analyze_customer_activity`, `query_products`, `rank_products`, `compare_products`, `calculate_revenue`, `get_revenue_trend`, `generate_report`, `export_report`, `compose_workspace`) plus **1** internal fallback handler (`analyze_failures_fallback`). `IntentType` defines **15** executable intents plus `CLARIFICATION_REQUIRED` and `UNSUPPORTED` (**17** total enum values).
- **Deterministic DAG Planning & Optimization:** `DeterministicWorkflowPlanner` and `WorkflowOptimizer` construct cycle-free DAGs, deduplicate identical read-only steps, and group independent branches into parallel execution waves.
- **Action-Level Authorization & Human Approval:** `PolicyEngine` validates every step against PostgreSQL-authoritative roles; mutating actions (`generate_report`) pause in `awaiting_approval` until explicitly approved.
- **Execution Verification, Retries & Fallbacks:** `verify_action_output()` checks schemas, tenant ownership, monetary reconciliation (`net == gross - refunded` in integer `*_cents`), and persisted records. Transient errors trigger bounded exponential backoff (`RETRY_MAX_ATTEMPTS=3`) and registered fallbacks (`analyze_failures_fallback`).
- **Checkpoint Recovery & Idempotency:** `WorkflowExecutor` enforces atomic lease fencing (`execution_generation`, `EXECUTION_LEASE_SECONDS=45`), SHA-256 `plan_digest` checks, checkpoint reuse (`POST /api/v1/workflows/{id}/resume`), and `(organization_id, idempotency_key)` uniqueness.
- **Adaptive Workspace Composition & Persistence:** `compose_workspace_contract()` builds `v2.0` contracts stored in `WorkflowStep` artifacts so `/workflows/{id}` restores without re-running actions or calling Gemini.
- **Auditable Execution:** Every plan, approval, rejection, claim, recovery, and CSV export appends an immutable record to `audit_logs`.

---

## F. System Architecture

```mermaid
flowchart LR
  Browser["Browser (Next.js 16 App Router)"] -->|"HTTPS / Supabase Auth"| SupaAuth["Supabase Auth (ES256 / RS256 JWKS)"]
  Browser -->|"Bearer JWT + REST / Fetch SSE"| FastAPI["FastAPI Modular Monolith (/api/v1)"]

  subgraph AuthBoundary["Authorization & Tenant Isolation Boundary"]
    FastAPI --> JWT["verify_supabase_jwt (PyJWT + JWKS)"]
    JWT --> Ctx["get_current_context (DB Role + Org)"]
    Ctx --> RLS["Transaction-Scoped RLS (set_config)"]
  end

  subgraph ControlPlane["AI Compilation vs Deterministic Control Plane"]
    Ctx --> Compiler["Gemini Intent Compiler (Structured JSON Only)"]
    Compiler -->|"CompiledIntent"| Normalizer["IntentNormalizer + ContextResolver"]
    Normalizer --> Planner["Deterministic DAG Planner + Optimizer + PolicyEngine"]
  end

  subgraph ExecutionPlane["Execution, Verification & Persistence"]
    Planner --> Registry["Allowlisted Action Registry (17 Handlers: 16 Primary + 1 Fallback)"]
    Registry --> Executor["WorkflowExecutor (Leased Parallel Waves + Approval Gate)"]
    Executor --> Verifier["Outcome Verifier & Recovery Policies"]
    Verifier --> Composer["Adaptive Workspace Composer (v2.0)"]
    Executor -->|"wayfold_runtime (Least-Privilege)"| PG["PostgreSQL 17 (13 RLS Tables: 12 App + alembic_version)"]
    Composer -->|"Authenticated SSE / JSON / CSV"| Browser
  end
```

For deeper architectural details, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## G. Workflow Execution Example

### Failure Investigation Execution DAG

For a failure investigation objective, `DeterministicWorkflowPlanner` builds a 4-step DAG where two independent analysis steps run in parallel after the initial transaction query:

```mermaid
flowchart LR
  Q["1. b0_query_failed_tx\n(query_transactions)"] --> A["2a. b0_analyze_failures\n(analyze_failures)"]
  Q --> C["2b. b0_affected_customers\n(get_affected_customers)"]
  A --> V["3. compose_view\n(compose_workspace)"]
  C --> V
```

1. **Wave 1 (`b0_query_failed_tx`):** Queries tenant-scoped failed transactions within the validated UTC window.
2. **Wave 2 (Parallel: `b0_analyze_failures` & `b0_affected_customers`):** Both depend only on `b0_query_failed_tx` and run concurrently (up to `EXECUTION_MAX_CONCURRENCY=3`) to correlate gateway failure events and affected customer records.
3. **Wave 3 (`compose_view`):** Verifies upstream artifacts and deterministically composes the Failure Investigation adaptive workspace.

### Verified Live Hosted Execution Example (Synthetic Data)

*Evaluator demonstration executed on the live hosted deployment against synthetic `spectov-evaluator` data:*

- **Objective:** `"Investigate failed transactions between November 28, 2026 and December 5, 2026, identify the likely causes and affected customers."`
- **Observed Database Facts:**
  - `573` transactions in the reporting period (`55` failed transactions, `9.59%` observed failure rate)
  - `52` affected customers
  - `$189,257` impacted transaction value *(aggregate value of failed transactions, not confirmed financial loss)*
  - `27` gateway timeout occurrences
  - `PayPulse Gateway`: `31` failures out of `128` transactions (`24.21%` observed PayPulse failure rate)
- **Inferred Contributing Factor:** Gateway timeout correlation surfaced separately with **Medium** confidence *(distinct from observed database counts)*.
- **Execution & Verification:** `4/4` actions succeeded, execution verification passed, observed hosted execution duration: **`9.554 seconds`** *(single observed hosted run including cross-region RTT; not a general performance benchmark)*.

---

## H. Engineering Decisions and Algorithms

- **Modular Monolith (`backend/app/`):** Separates API routers, intelligence compilation, workflow planning, execution/recovery, repositories, and services inside one deployable FastAPI service without distributed-orchestration overhead.
- **Structured Intent & Allowlisted Registry:** `CompiledIntent` (`extra="forbid"`) maps strictly to `ACTION_HANDLERS` (`O(1)` dictionary lookup across `17` registered handlers).
- **DAG Validation & Topological Sort (`backend/app/workflows/graph.py`):** Uses Kahn's algorithm with a `heapq` min-heap for deterministic tie-breaking in $O(V \log V + E)$ time and $O(V + E)$ space, bounded by `max_steps=12` and `max_edges=32`. Cycles, self-dependencies, and artifact mismatches fail validation.
- **Deterministic Optimization (`backend/app/workflows/optimizer.py`):** Deduplicates identical read-only `(action_id, canonical_parameters)` steps and remaps downstream dependencies without altering mutations or policy boundaries. This performs local deterministic deduplication rather than claiming globally optimal scheduling across arbitrary cost models.
- **Bounded Concurrency & Leases (`executor.py`, `execution_claims.py`):** Runs parallel stages with `EXECUTION_MAX_CONCURRENCY=3`, `ACTION_TIMEOUT_SECONDS=10.0`, atomic `UPDATE` claims, `execution_generation` fencing, and `EXECUTION_LEASE_SECONDS=45`.
- **Database Precision & Access Patterns:** Stores monetary values in integer minor units (`BigInteger *_cents`) and rates in basis points (`success_rate_bps`); uses parameterized SQLAlchemy queries, indexed filtering, server-side aggregation, and offset pagination.
- **Frontend Cache Isolation & Freshness (`providers.tsx`, `query-policies.ts`):** Applies query-specific `staleTime` policies (`dashboard`, `lists`, `workflows`, `audit`, `impact`, `studio`), streams progress via Fetch `POST` SSE (`Authorization: Bearer`), and cancels/clears `QueryClient` on sign-out, user switch, or org/role change.
- **Context Inheritance (`context_resolver.py`):** Inherits verified UTC intervals and up to `_MAX_INHERITED_PRODUCTS = 10` product IDs with explicit-date override precedence and `ContextProvenanceItem` tracking.

---

## I. Security Architecture

Wayfold enforces defense-in-depth across authentication, authorization, database isolation, AI boundaries, and API transport *(these are implemented engineering controls, not a formal security certification or third-party penetration test)*:

- **Authentication & JWT Validation (`backend/app/core/security.py`):** `verify_supabase_jwt()` verifies signature, `exp`, `iss`, `aud` (`authenticated`), and allowlisted algorithms (`ES256`, `RS256` via cached `PyJWKClient`; `alg=none` rejected).
- **Database-Authoritative RBAC (`deps.py`, `policies.py`):** Resolves `OrgRole` (`ADMIN`, `OPERATOR`, `ANALYST`, `VIEWER`) from `organization_memberships` in PostgreSQL on every request and enforces action-level permissions in `PolicyEngine` and `WorkflowExecutor`.
- **PostgreSQL RLS & Least-Privilege Runtime Role (`rls_policies.sql`, `runtime_role_bootstrap.sql`, `runtime_role.sql`):**
  - RLS is enabled on all **13** PostgreSQL tables (`12` application tables granted to `wayfold_runtime`, plus `alembic_version` locked down with RLS and no runtime grants); transaction-scoped `set_config('app.current_user_id', ..., true)` and `set_config('app.current_organization_id', ..., true)` enforce tenant isolation.
  - Production requires `RUNTIME_DATABASE_URL` connected as `wayfold_runtime` (`LOGIN`, `NOINHERIT`, `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOBYPASSRLS`, `NOREPLICATION`) with append-only `audit_logs` (`SELECT`/`INSERT` only).
- **AI, Input & Export Safeguards:** `DISALLOWED_OBJECTIVE_PATTERNS` blocks destructive/escalation/credential probes before calling Gemini; `generate_report` requires human approval and `(organization_id, idempotency_key)` uniqueness; `sanitize_csv_cell()` neutralizes CSV formula prefixes (`=`, `+`, `-`, `@`, `\t`, `\r`).
- **Transport & Production Guards (`config.py`, `middleware/security.py`):** Bounded request bodies (`1 MiB`), sliding-window rate limiting (`120` general / `30` sensitive requests per `60s`), strict `CORS_ORIGINS` (wildcards rejected), secret log redaction, and mandatory production guards (`ENABLE_DOCS=false`, `ENABLE_DEMO_FAILURE_INJECTION=false`).
- **Disabled Supabase Data API (`WF-12`):** PostgREST, GraphQL, and direct RPC endpoints are disabled at the Supabase project gateway (anonymous REST/GraphQL/RPC probes return HTTP `503` while Supabase Auth and FastAPI direct PostgreSQL connectivity remain `200`; authenticated direct Data API probes remain pending manual evaluator verification).

### Verified Evaluator RBAC Comparison

Using the exact same failure investigation objective (`"Investigate failed transactions between November 28, 2026 and December 5, 2026, identify the likely causes and affected customers."`):
- **Evaluator `ADMIN`:** Planned, executed (`4/4` actions), and verified cleanly.
- **Evaluator `VIEWER`:** Denied during planning (`403`) because `analyze_failures` and `get_affected_customers` are restricted from `VIEWER`.

---

## J. Impact and Benchmark Evidence

Authoritative synthetic benchmark evidence is committed in [docs/benchmarks/impact_evidence.json](docs/benchmarks/impact_evidence.json) (`benchmark_id: impact-20261203T111439Z`, `source_commit: 907adf1`):

| Comparable Scenario | Manual Interactions | Intent Interactions | Interaction Reduction | Outcome Equivalence |
| --- | ---: | ---: | ---: | --- |
| Product comparison | 6 | 3 | **50.0%** | Matched (4/4 invariants) |
| Approval-controlled report | 5 | 4 | **20.0%** | Matched (4/4 invariants) |
| Contextual continuation | 8 | 4 | **50.0%** | Matched (3/3 invariants) |

- **Mean Interaction Reduction (3 comparable scenarios):** **40.0%**
- **Aggregate Interaction Count (3 comparable scenarios):** **19 → 11 (`42.11%` reduction)**
- **Comparable Outcome Equivalence:** **3/3** comparable scenarios matched (`11/11` individual checked invariants across Scenarios 2, 3, and 4: `4 + 4 + 3`). Across all 6 entries in the bundle (adding Scenario 1 capability expansion `3`, Scenario 5 recovery `4`, and Planner microbenchmark `3`), **21** individual invariants are listed (`Scenario 1` has `matched: null` at scenario level because `comparable_to_manual: false`).
- **Capability-Expansion Scenario (`scenario_1_failure_investigation`):** Marked `comparable_to_manual: false` because the manual UI has no automated failure-reason and affected-customer correlation (`3` intent interactions).
- **Controlled Recovery (`scenario_5_controlled_recovery`):** `2` retry attempts, `1` recovered run, `0` duplicate mutations, `verification_status="passed"`, `13.0 ms` recovery execution (`43.282 ms` end-to-end with zero-delay sleep on local SQLite). *Note: Scenario 5 executes a read-only `FAILURE_INVESTIGATION` workflow, so its `duplicate_mutations=0` does not exercise a state-changing action. Actual state-changing mutation recovery is verified separately in an isolated PostgreSQL 16.16 integration test (`test_pg_actual_report_mutation_recovery_no_duplicate`: `REPORT_GENERATION`, `1` report committed before controlled interruption, checkpoint reused on resume, `1` total report and `0` duplicate mutations).*
- **Planner Microbenchmark (Committed Artifact & Local Release Measurement):**
  - Committed `impact_evidence.json`: `100` measured runs (`warmup_excluded=true`, excluding `5` warm-up runs), **median `0.1294 ms`**, **p95 `0.1785 ms`**.
  - Release validation measurement on `4c977e0` (`8` steps, `9` edges, `200` measured iterations after `10` warm-up runs, local Python 3.13): **median `0.1681 ms`**, **p95 `0.3442 ms`**, **max `0.6356 ms`** *(local deterministic planner computation only, not end-to-end hosted workflow latency)*.

> **Methodology & Limitations:** Scenarios 1–5 were measured at `n=1` on an isolated synthetic SQLite fixture (`1.0 ms` deterministic compiler fixture, not live Gemini latency). DB round-trip savings are planner estimates, and interaction reductions measure predefined scripted traces and fixture outcomes rather than independently measured human productivity or production-scale throughput. See [docs/benchmark-methodology.md](docs/benchmark-methodology.md) and [docs/engineering-evidence.md](docs/engineering-evidence.md).

---

## K. Technology Stack

| Category | Technologies & Versions | Selection Rationale |
| --- | --- | --- |
| **Frontend** | Next.js `^16.4.6` (App Router), React `^19.0.0`, TypeScript `^5.7.3`, Tailwind CSS `^4.0.9`, Lucide React `^0.475.0`, Motion `^12.4.7` | App Router SSR/client boundary, strict typing, and Porcelain & Petrol design tokens. |
| **Backend** | FastAPI `0.165.0`, Uvicorn `0.55.0`, Pydantic `2.14.4`, Structlog `25.5.0` | Async I/O, strict schema validation (`extra="forbid"`), and structured JSON logging. |
| **Database** | PostgreSQL 17 (Supabase), SQLAlchemy `2.1.9`, asyncpg `0.32.0`, Alembic `1.20.1` | Native Row-Level Security, composite tenant foreign keys, and async connection pooling. |
| **Authentication** | Supabase Auth (`@supabase/ssr ^0.6.1`, `@supabase/supabase-js ^2.49.1`), PyJWT `2.15.1` | Asymmetric JWKS (`ES256`/`RS256`) verification paired with PostgreSQL membership lookup. |
| **AI Integration** | Google Gen AI SDK (`google-genai 1.75.0`, `gemini-flash-lite-latest`) | Fast structured JSON schema compilation isolated behind `IntentProvider`. |
| **Workflow Orchestration** | **Custom Application Engine** (`planner.py`, `graph.py`, `optimizer.py`, `executor.py`) | Built in-house (no external orchestration framework) for strict `CompiledIntent` → DAG → RBAC → lease/checkpoint guarantees. |
| **State & Validation** | TanStack Query `^5.66.0`, Zustand `^5.0.3`, React Hook Form `^7.54.2`, Zod `^4.6.7` | Query-specific cache freshness, tenant-safe cache resets, and client form validation. |
| **Data Visualization** | Recharts `^2.15.1` | Composable responsive charts inside allowlisted Adaptive Workspace cards. |
| **Testing** | Pytest, Ruff, Vitest `^5.1.2`, Testing Library, Playwright `^1.65.2`, `@axe-core/playwright ^4.14.1` | Deterministic Mode A CI, opt-in Mode B live checks, and automated WCAG 2.0 A/AA audits. |
| **DevOps & Deployment** | GitHub Actions ([ci.yml](.github/workflows/ci.yml)), Docker (`python:3.13-slim`, `node:24-alpine`), Vercel, Render Oregon, Supabase Mumbai | Non-root container builds and separated frontend/backend/database hosting. |

---

## L. Repository Structure

```text
WayFold/
├── .github/workflows/ci.yml              # 3-job CI (backend, frontend, Playwright Mode A Chromium)
├── docker-compose.yml                    # Local PostgreSQL 16 + backend + frontend stack
├── backend/
│   ├── Dockerfile                        # Non-root Python 3.13-slim production image
│   ├── pyproject.toml                    # Ruff & Pytest configuration
│   ├── requirements.in / .lock           # Pinned runtime dependencies
│   ├── alembic/                          # Schema migrations (head: 20261202_0004)
│   ├── app/
│   │   ├── api/v1/                       # 10 FastAPI routers, deps, RBAC & RLS context
│   │   ├── core/                         # Config, PyJWT/JWKS security, rate limit, logging
│   │   ├── data/impact_evidence.json     # Packaged Impact Lab evidence artifact
│   │   ├── db/                           # Async SQLAlchemy engine & session lifecycle
│   │   ├── execution/                    # Executor, 17 handlers, verifier, recovery, composer
│   │   ├── intelligence/                 # Gemini provider, pre-checks, normalization, context
│   │   ├── models/ & repositories/       # ORM models & parameterized tenant-scoped queries
│   │   ├── schemas/ & services/          # Pydantic v2 contracts & business services
│   │   └── workflows/                    # Action registry, DAG planner, optimizer, policies
│   ├── scripts/                          # seed.py, RLS & runtime_role SQL, benchmarks, e2e server
│   └── tests/                            # 13 Pytest modules (unit, API, security, live PG/Gemini)
├── frontend/
│   ├── Dockerfile                        # Non-root Node 24-alpine standalone production image
│   ├── package.json / lock               # Node 24 frontend dependencies
│   ├── src/
│   │   ├── app/                          # Next.js App Router routes (/, /intent, /overview, etc.)
│   │   ├── components/                   # AppShell, WayfoldLogo, dashboard, theme switcher
│   │   ├── features/                     # Intent Canvas, Workspace Registry, Studio, Impact Lab
│   │   ├── lib/ & services/ & stores/    # Supabase SSR, query-policies, API/SSE client, Zustand
│   │   └── tests/                        # Vitest unit & cache isolation tests
│   └── e2e/                              # 14 Playwright specs (Mode A, Mode B @live, a11y)
└── docs/
    ├── ARCHITECTURE.md                   # System architecture, compiler, execution & security
    ├── SUPABASE_SETUP.md                 # Supabase Auth, RLS, runtime role & seed guide
    ├── deployment.md                     # Render Oregon + Vercel + Supabase deployment guide
    ├── benchmark-methodology.md          # Reproducible benchmark definitions & disclosures
    ├── engineering-evidence.md           # Verification gates & benchmark summary
    ├── browser-testing.md                # Playwright Mode A / Mode B guide
    ├── evaluator-guide.md                # Evaluator demonstration scenarios
    ├── screenshot-manifest.md            # 13-item screenshot inventory & capture status
    ├── assets/wayfold-logo.svg           # Porcelain & Petrol Wayfold SVG mark
    ├── benchmarks/                       # Committed JSON/CSV benchmark evidence
    └── screenshots/                      # Curated hosted application screenshots
```

---

## M. Getting Started

### Prerequisites
- Python `3.13+` (minimum `>=3.12`), Node.js `24+`, npm, and a Supabase project (or local Docker PostgreSQL).
- A Google Gemini API key (backend-only).

### 1. Clone & Configure Environment Variables
```bash
git clone https://github.com/notr3bel/WayFold.git
cd WayFold
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local
```

Populate placeholders only (never commit real secrets or use privileged `postgres` credentials for production runtime):
- **Backend (`backend/.env`):** `DATABASE_URL` (for migrations/seeding), `RUNTIME_DATABASE_URL` (for least-privilege `wayfold_runtime` execution; required when `ENVIRONMENT=production`), `SUPABASE_URL`, `SUPABASE_JWT_ALLOWED_ALGORITHMS=["ES256","RS256"]`, `GEMINI_API_KEY`, `CORS_ORIGINS=["http://localhost:3000"]`, `ENABLE_DOCS=true` (local dev only), `ENABLE_DEMO_FAILURE_INJECTION=false`.
- **Frontend (`frontend/.env.local`):** `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `NEXT_PUBLIC_API_URL=http://localhost:8000`.

### 2. Database Migrations, RLS, Runtime Role & Synthetic Seed
Follow [docs/SUPABASE_SETUP.md](docs/SUPABASE_SETUP.md):
```bash
cd backend
python -m venv .venv
# Activate .venv, then install pinned dependencies:
pip install -r requirements.lock -r requirements-dev.lock
alembic upgrade head
```
In the Supabase SQL Editor, apply `backend/scripts/runtime_role_bootstrap.sql`, `backend/scripts/rls_policies.sql`, and `backend/scripts/runtime_role.sql` in order, then seed synthetic data and link demo accounts:
```bash
python -m scripts.seed
python -m scripts.provision_demo_accounts
```

### 3. Start Local Development or Docker Compose
```bash
# Terminal 1 — Backend (from backend/)
uvicorn app.main:app --reload --port 8000

# Terminal 2 — Frontend (from frontend/)
npm ci
npm run dev
```
Or run the containerized stack (`cp .env.example .env` first):
```bash
docker compose up --build
```

---

## N. Testing and Engineering Verification

- **Backend Unit, API & Security (`backend/`):**
  ```bash
  ruff check . && ruff format --check . && pytest -v
  ```
  Verified on `4c977e0`: `ruff check .` passed, `ruff format --check .` (`108` files) passed, and standard isolated `pytest -v` passed (**118 passed, 8 opt-in skipped**). *(Test counts reflect verified regression cases, not line/branch code coverage percentages.)*
- **Isolated PostgreSQL 16.16 Integration & Security (`backend/`):**
  With `RUN_LIVE_PG_TESTS=1` against disposable local PostgreSQL 16.16 (`wayfold_runtime` + RLS + Alembic `20261202_0004`): **6 passed** (`test_live_postgres_execution.py`: 2, `test_milestone83a_postgres_closure.py`: 4, covering lease renewal/fencing, >500-row JSONB audit filtering, exact 3-product contextual inheritance, and actual `REPORT_GENERATION` mutation recovery), and `python -m scripts.runtime_security_smoke_test` **passed**.
- **Live Gemini Compilation (`backend/`):**
  `RUN_LIVE_GEMINI_TESTS=1 pytest tests/test_live_gemini.py` **passed** (`17.67s`) and in-memory Scenarios A–F passed in Milestone 8.3 *(note: a transient upstream Gemini `503` occurred during a Milestone 8.3A re-check)*.
- **Frontend Static & Unit Checks (`frontend/`):**
  ```bash
  npm run typecheck && npm run lint && npm test && npm run build
  ```
  Verified on `4c977e0`: `tsc --noEmit` (`0` errors), `eslint .` (`0` errors, `2` reviewed `@next/next/no-location-assign-relative-destination` warnings), Vitest (**38 passed** across `4` test files), and `next build` succeeded.
- **Playwright Mode A Deterministic Browser & Accessibility (`frontend/`):**
  ```bash
  npm run test:e2e -- --project=chromium --grep-invert "@live|@benchmark"
  ```
  Verified on `4c977e0`: **35/35 Desktop Chromium** passed (`23/23` + `12/12` in 2 clean batches to stay under the E2E test-server per-minute rate limit) and **35/35 Mobile Chromium** passed (`23/23` + `11/12` in batches, with `milestone6-context.spec.ts` passing `1/1` on standalone rerun).
- **CI & Production Acceptance (`main` at `4c977e0`):** GitHub Actions CI ([ci.yml](.github/workflows/ci.yml)) is **owner-confirmed green**, and **21/21** production acceptance checks passed on the hosted Vercel + Render + Supabase deployment.

---

## O. Deployment

- **Frontend:** Vercel (`https://wayfold-sable.vercel.app`)
- **Backend:** Render Oregon (`https://wayfold-backend-us.onrender.com`) using `backend/Dockerfile`
- **Database & Auth:** Supabase Mumbai (`ap-south-1`) with `wayfold_runtime` + RLS
- **AI Compiler:** Google Gemini Developer API (`GEMINI_API_KEY`, backend-only)

**Operational Disclosures:** Render free-tier web services sleep when idle (~30–60s cold start), and Render Oregon ↔ Supabase Mumbai incurs cross-region RTT (~2.1–3.8s on uncached API calls), mitigated on repeat navigation by frontend TanStack Query freshness policies. No high-availability SLA or production-scale load testing is claimed. Full guide: [docs/deployment.md](docs/deployment.md).

---

## P. Evaluator Guide

1. Open [https://wayfold-sable.vercel.app](https://wayfold-sable.vercel.app) and sign in on `/login` using the separately supplied `spectov-evaluator` credentials *(never stored in this repository)*. Allow ~30–60s on first request if Render is waking from idle.
2. **Failure Investigation (`ADMIN`):** Submit `"Investigate failed transactions between November 28, 2026 and December 5, 2026, identify the likely causes and affected customers."` (fixed historical dates ensure deterministic seeded results).
3. **Product Comparison & Contextual Continuation (`ADMIN`):** Submit `"Compare the top three products by revenue over the last 30 days."`, then follow up with `"Compare these same products by revenue over the last seven days."` to observe exact `product_ids` inheritance.
4. **Approval-Controlled Report (`ADMIN`):** Submit `"Generate a revenue report for the previous calendar month."` to inspect the mandatory **Approve Plan** gate and CSV export.
5. **Security Enforcement (`VIEWER`):** Sign in as `VIEWER` and submit the failure investigation or report objective to verify fail-closed `403` planning denial.
6. **Explore Consoles:** Visit **Intelligence Studio (`/intelligence`)**, **Impact Lab (`/impact-lab`)**, **Workflows (`/workflows`)**, and **Audit Trail (`/audit-trail`)**.

Full walkthrough: [docs/evaluator-guide.md](docs/evaluator-guide.md).

---

## Q. Limitations and Future Scope

**Current Limitations:**
- Operates on a synthetic enterprise commerce dataset with no live external payment gateway integrations.
- Supports a finite allowlist of **17 registered action handlers** (`16` primary + `1` internal fallback) across **15 executable intents**, rather than arbitrary third-party website automation.
- Depends on external Google Gemini API availability and regional eligibility (transient upstream `503` responses can occur).
- Render free-tier cold starts (~30–60s), Oregon↔Mumbai cross-region latency, and Supabase Session Pooler connection limits apply.
- Benchmark evidence reflects controlled synthetic fixtures; no production-scale load testing or formal security certification/penetration test has been performed.
- `WorkflowOptimizer` performs scoped local deterministic deduplication rather than guaranteeing globally shortest-path scheduling.
- Cross-browser E2E validation focused on Desktop and Mobile Chromium (`chromium` / `mobile-chromium` CI targets); Firefox/WebKit runs experienced parallel-worker contention and were not re-executed individually.
- Authenticated direct Supabase Data API (`ADMIN`/`VIEWER`) probes remain pending manual token verification (anonymous REST/GraphQL/RPC probes confirmed HTTP `503`).

**Future Opportunities:**
- Co-locating backend and database in a single cloud region to eliminate cross-region RTT.
- Production-scale observability and workload load validation.
- Expanding the registered action catalog to additional enterprise domains and integrations.

---

## R. Third-Party Technologies and AI Assistance

- **Third-Party Frameworks & Services:** Next.js, React, FastAPI, SQLAlchemy, Pydantic, TanStack Query, Zustand, Recharts, Tailwind CSS, Supabase (Auth & PostgreSQL), Google Gemini (`google-genai`), Playwright, Vitest, Pytest, Vercel, and Render.
- **Dataset Provenance:** All operational and benchmark records are synthetically generated (`backend/scripts/seed.py` and `backend/scripts/benchmark_impact_lab.py`).
- **AI-Assisted Development:** Antigravity and ChatGPT were used for development and documentation assistance.
- **License:** No `LICENSE` file is currently present in the repository; all repository rights remain reserved by the author unless a license is explicitly added.
