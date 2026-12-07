# Wayfold Engineering Evidence Summary

## 1. Benchmark & Verification Artifacts
- **Impact Lab Evidence Bundle**: [docs/benchmarks/impact_evidence.json](benchmarks/impact_evidence.json) (schema `1.0`, `benchmark_id: impact-20261203T111439Z`, `source_commit: 907adf1`).
- **Planner Microbenchmark**: `backend/scripts/benchmark_planner.py`.
- **Recovery & Checkpoint Benchmark**: `backend/scripts/benchmark_recovery.py` ([docs/benchmarks/recovery_benchmark.json](benchmarks/recovery_benchmark.json), [docs/benchmarks/recovery_benchmark.csv](benchmarks/recovery_benchmark.csv)).
- **Browser Interaction Benchmark**: `frontend/e2e/specs/benchmark.spec.ts` ([docs/benchmarks/browser_benchmark.json](benchmarks/browser_benchmark.json)).

## 2. Reproducing Benchmark Measurements
From `backend/`:
```powershell
.\.venv\Scripts\python.exe -m scripts.benchmark_impact_lab
.\.venv\Scripts\python.exe -m scripts.benchmark_planner
.\.venv\Scripts\python.exe -m scripts.benchmark_recovery
```
From `frontend/`:
```powershell
$env:E2E_LIVE="0"; npx playwright test e2e/specs/benchmark.spec.ts --project=chromium
```

## 3. Verified Test Suites & Gates

| Gate | Latest Observed Result | Scope & Notes |
| --- | --- | --- |
| **Backend Pytest & Ruff** | **118 passed, 8 opt-in skipped** | `ruff check .`, `ruff format --check .` (`108` files), unit/API/security/planner/recovery tests (`4c977e0`) |
| **Isolated PostgreSQL 16.16** | **6 passed** | `test_live_postgres_execution.py` (2) + `test_milestone83a_postgres_closure.py` (4): `wayfold_runtime` + RLS, lease renewal/fencing, >500-row JSONB audit filtering, exact 3-product inheritance, and `REPORT_GENERATION` mutation recovery |
| **Live Gemini Compilation** | **Passed (M8.3)** | `test_live_gemini_demonstration_scenarios` (`17.67s`) + Scenarios A–F *(transient upstream `503` observed during M8.3A re-check)* |
| **Runtime DB Security Smoke** | **Passed** | `python -m scripts.runtime_security_smoke_test` against `wayfold_runtime` (PostgreSQL 16.16) |
| **Frontend TypeScript, ESLint & Build** | **Passed** | `npm run typecheck`, `npm run lint` (`0` errors, `2` reviewed warnings), `npm run build` (`4c977e0`) |
| **Frontend Unit Tests** | **38 passed** | Vitest + Testing Library (`format`, `query-cache`, `sse-execution`, `workspace`) |
| **Playwright Mode A (Desktop Chromium)** | **35 passed** | Deterministic Chromium + `e2e_test_server.py` + `axe-core` (executed locally in 2 clean batches `23+12` to stay under the per-minute test-server rate limit; CI runs all 35 in a single job) |
| **Playwright Mode A (Mobile Chromium)** | **35 passed** | Pixel 7 viewport + `axe-core` (`23+11` in 2 batches + `1/1` standalone rerun of `milestone6-context.spec.ts`) |
| **Keyboard Shortcut Regression** | **10 passed (`--repeat-each=10 --retries=0`)** | `intent-canvas.spec.ts` (`enforces VIEWER restrictions...`) verifying deterministic `data-shortcuts-ready` sync |
| **Playwright Mode B (Live)** | **7 passed** | Live Supabase Auth + PostgreSQL RLS + Google Gemini (`E2E_LIVE=1`, `52e0ad3`) |
| **Hosted Evaluator & Production Gates** | **21/21 passed** | Owner-confirmed production acceptance on Vercel + Render Oregon + Supabase (`4c977e0`) |
| **GitHub Actions CI Workflow** | **Owner-confirmed green** | Defined in [.github/workflows/ci.yml](../.github/workflows/ci.yml) on `push`/`pull_request` to `main` |

## 4. Summary of Verified Capabilities
1. **Interaction Reduction**: Comparable workflows (`Product Comparison`: `6 -> 3`, `50.0%`; `Approval-based Revenue Report`: `5 -> 4`, `20.0%`; `Contextual Follow-Up`: `8 -> 4`, `50.0%`) yield a `40.0%` mean interaction reduction (`19 -> 11` aggregate, `42.11%`) while preserving mandatory human approval gates.
2. **Outcome Equivalence**: Intent-native workflow outputs match direct repository queries across `3/3` comparable scenarios (`11/11` checked invariants across comparable scenarios; `21/21` individual checked invariants across all 6 benchmark entries).
3. **Reliability & Mutation Idempotency**: Impact Lab Scenario 5 (`scenario_5_controlled_recovery`) runs a read-only `FAILURE_INVESTIGATION` workflow (`2` retry attempts, `1` recovered run, `AuditLog` persistence, `passed` verification). Actual state-changing mutation idempotency is verified separately on PostgreSQL 16.16 in `test_pg_actual_report_mutation_recovery_no_duplicate` (`REPORT_GENERATION`, `1` report committed before interruption, checkpoint reused on resume, `1` total report, `0` duplicate mutations).
4. **Local Planner Performance (`4c977e0`)**: Controlled local microbenchmark (`8` steps, `9` edges, `200` measured iterations after `10` warm-up runs) measured **median `0.1681 ms`**, **p95 `0.3442 ms`**, **max `0.6356 ms`** (deterministic local planner latency only, not hosted end-to-end latency).
5. **Live Stack**: Mode B live integration and owner-verified production acceptance (`21/21`) confirm end-to-end execution against Supabase Auth, PostgreSQL (`wayfold_runtime` + RLS), and Google Gemini structured intent compilation.
