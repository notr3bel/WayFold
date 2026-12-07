# Wayfold Evaluator Demonstration Guide

This guide helps hackathon evaluators verify **Wayfold Operations OS** against the live hosted deployment without exposing credentials or secrets in the repository.

---

## 1. Access & Environments

- **Live Web Application:** [https://wayfold-sable.vercel.app](https://wayfold-sable.vercel.app)
- **Backend Health Endpoint:** [https://wayfold-backend-us.onrender.com/api/v1/health](https://wayfold-backend-us.onrender.com/api/v1/health)
- **Credentials:** Sign in on `/login` using the separately supplied `spectov-evaluator` credentials (`ADMIN` and `VIEWER` accounts). Never commit or share evaluator passwords in repository files or issues.
- **Cold-Start & Latency Expectation:** The backend runs on Render's free tier (Oregon, US West) connecting to Supabase PostgreSQL (Mumbai, `ap-south-1`). After inactivity, the first request may experience a **~30–60 second cold start**. Subsequent uncached API calls reflect cross-region RTT (~2–4 seconds), while repeat workspace/dashboard navigation uses frontend TanStack Query freshness caching.

---

## 2. Role Boundaries

| Role | Capabilities | Expected Behavior |
| --- | --- | --- |
| **`ADMIN`** | Full read/analysis intents, report generation (`generate_report`), approval/rejection, CSV export, Intelligence Studio Playground, Audit Trail | Plans, approves, executes, and exports all supported workflows. |
| **`VIEWER`** | Read-only operational dashboards and restricted read queries | Mutating intents (`generate_report`) and restricted analytical actions (`analyze_failures`, `get_affected_customers`) are denied fail-closed by the backend (`403`) during planning/execution. |

---

## 3. Recommended Demonstration Scenarios (Synthetic Data)

> **Date Window Tip:** All seeded evaluator data is synthetic. Using explicit historical dates ensures deterministic results regardless of when the evaluation takes place.

### Scenario 1 — Failure Investigation (`ADMIN`)
1. Sign in with the **Evaluator `ADMIN`** account (lands on **Intent Canvas** `/intent`).
2. Submit the fixed historical objective:
   ```text
   Investigate failed transactions between November 28, 2026 and December 5, 2026, identify the likely causes and affected customers.
   ```
3. Inspect the generated 4-step DAG (`query_transactions` → parallel `analyze_failures` + `get_affected_customers` → `compose_workspace`), click **Execute Plan**, and observe live Fetch SSE updates.
4. Review the **Failure Investigation** workspace:
   - **Observed database facts:** 573 transactions, 55 failed transactions (`9.59%` observed failure rate), 52 affected customers, `$189,257` impacted transaction value (not confirmed financial loss), `27` gateway timeout occurrences, `PayPulse Gateway` (`31` failures out of `128` transactions, `24.21%` failure rate).
   - **Inferred contributing factor:** Medium-confidence gateway timeout correlation separated from raw database counts.

### Scenario 2 — Product Comparison (`ADMIN`)
1. On **Intent Canvas** (`/intent`), submit:
   ```text
   Compare the top three products by revenue over the last 30 days.
   ```
2. Execute the 3-step plan and inspect the ranked product cards, Recharts comparison chart, and comparative metrics table.

### Scenario 3 — Contextual Continuation (`ADMIN`)
1. From the completed **Product Comparison** workspace, use the contextual continuation composer (or `Ctrl+K`) and submit:
   ```text
   Compare these same products by revenue over the last seven days.
   ```
2. Verify that the exact 3 `product_ids` from Scenario 2 are inherited while the explicit 7-day window overrides the prior 30-day period, shown in the context provenance indicator.

### Scenario 4 — Approval-Controlled Report & CSV Export (`ADMIN`)
1. Submit:
   ```text
   Generate a revenue report for the previous calendar month.
   ```
2. Observe that planning pauses at **`awaiting_approval`** because `generate_report` is a non-read-only mutation.
3. Click **Approve Plan** and execute, then verify the persisted report and download the sanitized CSV export.

### Scenario 5 — Fail-Closed RBAC Denial (`VIEWER`)
1. Sign out and sign in with the **Evaluator `VIEWER`** account.
2. Submit the same failure investigation objective from Scenario 1 (or a report generation objective).
3. Verify that the backend denies the request (`403`) because `analyze_failures` and `get_affected_customers` (and `generate_report`) are restricted for `VIEWER`, even if requested directly.

### Scenario 6 — Supporting Consoles (`ADMIN`)
- **Operations Overview (`/overview`):** Traditional KPI dashboard and charts with a direct **Open Intent Canvas** button.
- **Intelligence Studio (`/intelligence`):** Explore Engine Overview, Intent Playground, Capability Explorer (17 registered handlers across 15 executable intents), and Execution & Recovery telemetry.
- **Impact Lab (`/impact-lab`):** Inspect the reproducible benchmark evidence (`impact-20261203T111439Z`) alongside separated live tenant telemetry.
- **Workflows (`/workflows`) & Audit Trail (`/audit-trail`):** Restore completed workspaces without re-execution and inspect append-only audit logs.

---

## 4. Known Limitations

- **Synthetic Data:** All commerce, transaction, and benchmark figures use synthetic records; no live payment gateways are connected.
- **Free-Tier Cold Starts & Cross-Region RTT:** Render free-tier wakes in ~30–60s; uncached API calls reflect Oregon↔Mumbai RTT.
- **External AI Availability:** Intent compilation relies on Google Gemini (`gemini-flash-lite-latest`), which can occasionally experience transient `503` availability errors.
- **Disabled Direct Data API:** Supabase PostgREST/GraphQL/RPC endpoints are disabled (`503`); all application data flows through FastAPI + `wayfold_runtime` + RLS.
