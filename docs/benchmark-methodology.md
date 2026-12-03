# Wayfold Benchmark Methodology

## 1. Purpose & Scope
This document defines the reproducible engineering benchmark methodology for Wayfold's **Impact Lab**. Measurements evaluate interaction efficiency, compilation/planning/execution latencies, workflow optimization estimates, outcome equivalence, and controlled reliability behaviors.

## 2. Measurement Definitions
- **Discrete Interaction**: One deliberate user action (clicking a navigation link, applying a filter, submitting a natural-language objective, confirming an approval, or initiating a CSV export). Individual keystrokes are **not** counted.
- **Interaction Reduction Percentage**:
  $$\text{Interaction Reduction (\%)} = \frac{\text{Manual Interactions} - \text{Intent Interactions}}{\text{Manual Interactions}} \times 100$$
- **Mandatory Approvals**: Approval-gated mutations (e.g., `generate_report`) include the human approval click in the intent-native interaction count.
- **Latency Separation**:
  - `ai_compile_ms`: Intent compilation provider latency (`1ms` deterministic provider in Mode A/SQLite; live Gemini network latency in Mode B).
  - `planner_ms`: Deterministic DAG construction, optimization, topological sorting, and policy validation.
  - `execution_ms`: Action handler execution and database queries.
  - `end_to_end_ms`: Total elapsed objective-to-workspace duration.

## 3. Execution Environments
- **Mode A / Isolated SQLite (`isolated-sqlite-deterministic`)**: Runs via `python -m scripts.benchmark_impact_lab` on a temporary SQLite database with synthetic Meridian Commerce fixtures (`n=1` per end-to-end workflow scenario; `n=100` with 5 warm-up runs excluded for the deterministic planner microbenchmark).
- **Mode A Browser (`playwright-mode-a-deterministic`)**: Runs via `npx playwright test e2e/specs/benchmark.spec.ts --project=chromium` against `e2e_test_server.py`.
- **Mode B Live**: Live Supabase Auth, PostgreSQL (`wayfold_runtime`), and Gemini compilation (`E2E_LIVE=1`), paced to respect per-minute rate limits.

## 4. Disclosed Limitations
- Synthetic datasets are used for reproducible laboratory measurements; they do not represent production-scale load testing.
- Scripted browser and backend timings reflect automated system execution, not human operator cognitive or typing speed.
- Database round-trip savings reported by `WorkflowOptimizer` are **planner estimates**, not SQL wire-protocol counters.
- Scenarios without an equivalent manual UI workflow (e.g., automated root-cause failure correlation) are marked `comparable_to_manual: false` rather than inventing manual interaction counts.
