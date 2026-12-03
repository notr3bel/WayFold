# Wayfold Milestone 5 Benchmark Methodology & Results

## Methodology

- **Dataset & Environment**: Isolated deterministic Mode A SQLite dataset (40 transactions for backend recovery microbenchmark; full Mode A seeded dataset for Playwright browser benchmarks).
- **Interaction Counting**: Counts all user-visible interactions consistently across manual and intent-native flows: text entry, navigation, filter selection, plan submission, approval confirmation, workflow execution, and workspace opening.
- **Timing Distinction**: Automated Playwright task durations measure deterministic browser execution speed and **are not** equivalent to human task completion time. Deterministic planner microbenchmarks (`n=50`) are separated from LLM network latency.
- **Reduction Formula**: `((manual_interactions - intent_interactions) / manual_interactions) * 100`.

## Reproducible Commands

```powershell
# Backend deterministic planner & recovery benchmark
cd backend
.\.venv\Scripts\python.exe -m scripts.benchmark_recovery

# Automated Playwright browser benchmark (Scenarios A, B, C)
cd ..\frontend
$env:E2E_LIVE="0"; $env:E2E_BACKEND_URL="http://127.0.0.1:8011"; $env:E2E_FRONTEND_URL="http://localhost:3001"
npx playwright test e2e/specs/benchmark.spec.ts --project=chromium
```

## Generated Artifacts

- `docs/benchmarks/recovery_benchmark.json` & `docs/benchmarks/recovery_benchmark.csv`
- `docs/benchmarks/browser_benchmark.json`
