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
| **Backend Pytest & Ruff** | **72 passed, 3 opt-in skipped** | `ruff check .`, `ruff format --check .`, unit/API/security/recovery tests (`1904dd8`) |
| **Opt-in Live PG + Gemini** | **3 passed** | Live Supabase `wayfold_runtime` + live Gemini (`RUN_LIVE_PG_TESTS=1`, `RUN_LIVE_GEMINI_TESTS=1`) |
| **Runtime DB Security Smoke** | **Passed** | `python -m scripts.runtime_security_smoke_test` against `wayfold_runtime` |
| **Frontend TypeScript, ESLint & Build** | **Passed** | `npm run typecheck`, `npm run lint` (`0` errors), `npm run build` (`a96a37d` source) |
| **Frontend Unit Tests** | **25 passed** | Vitest + Testing Library (`src/tests/query-cache.test.tsx`, `src/tests/workspace.test.tsx`) |
| **Playwright Mode A (Desktop Chromium)** | **35 passed** | Deterministic Chromium + `e2e_test_server.py` + `axe-core` (executed locally in 2 clean batches to stay under the `200/60s` sensitive test-server rate limit; CI runs all 35 in a single job) |
| **Playwright Mode A (Mobile Chromium)** | **35 passed** | Pixel 7 viewport + `axe-core` (executed locally in 2 clean batches) |
| **Keyboard Shortcut Regression** | **10 passed (`--repeat-each=10 --retries=0`)** | `intent-canvas.spec.ts` (`enforces VIEWER restrictions...`) verifying deterministic `data-shortcuts-ready` sync |
| **Playwright Mode B (Live)** | **7 passed** | Live Supabase Auth + PostgreSQL RLS + Google Gemini (`E2E_LIVE=1`, `52e0ad3`) |
| **Hosted Evaluator Scenarios** | **6/6 passed (Scenarios A–F)** | Hosted Vercel + Render Oregon with isolated `spectov-evaluator` accounts |
| **GitHub Actions CI Workflow** | **3 jobs (`backend`, `frontend`, `e2e`)** | Defined in [.github/workflows/ci.yml](../.github/workflows/ci.yml) on `push`/`pull_request` to `main` |

## 4. Summary of Verified Capabilities
1. **Interaction Reduction**: Comparable workflows (`Product Comparison`: `6 -> 3`, `50.0%`; `Approval-based Revenue Report`: `5 -> 4`, `20.0%`; `Contextual Follow-Up`: `8 -> 4`, `50.0%`) yield a `40.0%` mean interaction reduction (`19 -> 11` aggregate, `42.11%`) while preserving mandatory human approval gates.
2. **Outcome Equivalence**: Intent-native workflow outputs match direct repository queries across `3/3` comparable scenarios (`11/11` checked invariants across comparable scenarios; `21/21` individual checked invariants across all 6 benchmark entries).
3. **Reliability**: Controlled fault-injection verifies bounded transient retries (`2` attempts, `1` recovered run), `AuditLog` persistence, outcome verification (`passed`), and `0` duplicate report mutations.
4. **Live Stack**: Mode B live integration and hosted evaluator walkthroughs verify end-to-end execution against Supabase Auth, PostgreSQL (`wayfold_runtime` + RLS), and Google Gemini structured intent compilation.
