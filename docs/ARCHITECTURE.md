# Wayfold Architecture & Engineering Decisions (Milestone 1 & Milestone 2)

## 1. System Architecture Diagram

```text
+-------------------------------------------------------------------------+
|                        Next.js 16 App Router UI                         |
|  IntentCommandBar (Ctrl+K) | WorkflowPlanPreview | DAG / Ordered List   |
|  Overview | Transactions | Customers | Products | Reports | Workflows   |
+------------------------------------+------------------------------------+
                                     | HTTPS + Supabase ES256 JWT
                                     v
+-------------------------------------------------------------------------+
|                    FastAPI Modular Monolith (/api/v1)                   |
|  RequestContextMiddleware (Correlation ID, Security Headers, Body Cap)  |
|  RateLimitMiddleware (Bounded Sliding Window: General 120/m, Sens 30/m) |
+------------------------------------+------------------------------------+
                                     |
          +--------------------------+--------------------------+
          v                                                     v
+-------------------+                                 +-------------------+
| Workspace Layer   |                                 | IntentOS Layer    |
| - DashboardSvc    |                                 | - IntentCompiler  |
| - TransactionSvc  |                                 |   (Gemini / Fake) |
| - CustomerSvc     |                                 | - IntentNormalizer|
| - ProductSvc      |                                 | - PolicyEngine    |
| - ReportSvc       |                                 | - Planner + DAG   |
+---------+---------+                                 | - Optimizer       |
          |                                           +---------+---------+
          |                                                     |
          +--------------------------+--------------------------+
                                     v
+-------------------------------------------------------------------------+
|                 Supabase PostgreSQL 17 (asyncpg + TLS)                  |
|  12 Tenant-Isolated Tables + Composite FKs + RLS + Least-Priv Grants    |
+-------------------------------------------------------------------------+
```

## 2. Intent Intelligence & Deterministic Planning (Milestone 2)
- **Provider Abstraction (`app/intelligence/provider.py`)**: `IntentProvider` decouples `IntentCompiler` from `google-genai` (`GeminiIntentProvider` using `gemini-flash-lite-latest`), enabling deterministic `FakeIntentProvider` unit tests and bounded timeouts/retries/concurrency (`asyncio.Semaphore`).
- **External AI Data Boundary & Prompt Injection Defense**:
  - Gemini receives ONLY the user's objective text and constrained system instruction—never DB credentials, JWTs, `organization_id`, role values, or customer/transaction datasets.
  - Deterministic pre-checks (`DISALLOWED_OBJECTIVE_PATTERNS`) reject destructive SQL/refund/role-escalation/credential probes before calling the AI provider.
  - AI output is validated strictly against `CompiledIntent` (`extra="forbid"`) and normalized deterministically with an injected UTC clock (`IntentNormalizer`).
- **Action Registry (`app/workflows/registry.py`)**: Immutable `ActionDefinition` catalogue with `O(1)` dictionary lookup (`16` registered capabilities). In Milestone 2, `execution_enabled=False` on all actions.
- **Authorization & Policy Engine (`app/workflows/policies.py`)**: Fail-closed RBAC bound to authoritative PostgreSQL `organization_memberships`. Compound objectives containing any denied action are rejected as a whole (`outcome="denied"`), never silently dropping denied steps.
- **Graph Validation & Complexity (`app/workflows/graph.py`)**:
  - Uses adjacency lists and Kahn's algorithm with a `heapq` min-heap for deterministic tie-breaking.
  - **Time complexity**: `O(V log V + E)` where `V <= 12` steps and `E <= 32` edges. **Space complexity**: `O(V + E)`.
  - Rejects duplicate step keys, unknown actions, self-dependencies, missing dependencies, cycles, artifact incompatibilities, and oversized graphs.
- **Workflow Optimizer (`app/workflows/optimizer.py`)**: Eliminates duplicate read-only steps with identical `(action_id, normalized_parameters)` signatures and remaps downstream dependencies, while never merging mutations or bypassing policy checks.
- **Clarification & Retention Policy**: `ClarificationStore` is bounded (`max_entries=1000`, `ttl_seconds=900`) and strictly keyed by `(token, user_id, organization_id)` to prevent cross-user/cross-tenant reuse. Rejected/denied prompts are not persisted in `workflow_runs`; `audit_logs` stores only structured lifecycle metadata (`intent_type`, `action_count`, `risk_level`, `role`), never raw secrets or rejected prompts.

## 3. Performance & Complexity Summary
- **Deterministic Planner**: `O(V log V + E)` over bounded DAGs (`V <= 12`). Measured `median = 0.1215ms` (`p95 = 0.1932ms`) for a 4-branch compound DAG across 200 iterations on local hardware.
- **Offset Pagination (`transactions`, `customers`, `products`, `workflows`)**: `O(offset + k)` on indexed sort keys and up to `O(M log M)` + `O(M)` for `COUNT(*)` and `ILIKE` substring filters over `M` tenant rows.
- **Database & Monetary Precision**: Integer minor currency units (`BigInteger *_cents`) and basis points (`success_rate_bps`); zero floating-point financial arithmetic.

## 4. Milestone 3 Integration Points
Milestone 3 will introduce `ExecutionEngine` consuming persisted `WorkflowRun` + `WorkflowStep` records, re-validating `PolicyEngine` permissions at execution time, invoking existing `WorkspaceService`/`DashboardService`/`ReportService` methods mapped by `action_id`, and recording execution outcomes in `audit_logs`.
