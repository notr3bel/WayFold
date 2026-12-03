# Wayfold Engineering Evidence Summary

## 1. Evidence Artifacts
- **Impact Lab Evidence Bundle**: `docs/benchmarks/impact_evidence.json` (schema v1.0, validated by `BenchmarkEvidenceBundle`).
- **Planner Microbenchmark**: `backend/scripts/benchmark_planner.py`.
- **Recovery & Checkpoint Benchmark**: `backend/scripts/benchmark_recovery.py` (`docs/benchmarks/recovery_benchmark.json`, `docs/benchmarks/recovery_benchmark.csv`).
- **Browser Interaction Benchmark**: `frontend/e2e/specs/benchmark.spec.ts` (`docs/benchmarks/browser_benchmark.json`).

## 2. Reproducing Measurements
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

## 3. Summary of Verified Capabilities
1. **Interaction Reduction**: Comparable workflows (`Product Comparison`, `Revenue Report`, `Contextual Continuation`) demonstrate `20%` to `50%` discrete interaction reduction while preserving mandatory human approval gates.
2. **Outcome Equivalence**: Intent-native workflow outputs match direct repository queries for product IDs, ranking metrics, net revenue aggregates, reporting periods, and exact inherited product sets across differing date windows.
3. **Reliability**: Controlled fault-injection verifies bounded transient retries, `AuditLog` persistence, outcome verification (`passed`), and `0` duplicate report mutations.
4. **Live Stack**: Mode B live integration tests verify end-to-end execution against Supabase Auth, PostgreSQL (`wayfold_runtime` + RLS), and Gemini structured intent compilation.
