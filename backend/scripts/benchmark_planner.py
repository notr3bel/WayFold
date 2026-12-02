"""Deterministic workflow planner performance benchmark (independent of Gemini).

Measures graph validation, topological sorting, optimization, and total planning
time across synthetic workflows of size V=4, 8, 12 over repeated runs.

Usage:
    python -m scripts.benchmark_planner
"""

import statistics
import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from app.core.security import CurrentContext, OrgRole
from app.schemas.intent import IntentType, NormalizedIntent, RankingMetric
from app.schemas.workflow import WorkflowStepPlan
from app.workflows.graph import validate_and_toposort
from app.workflows.optimizer import WorkflowOptimizer
from app.workflows.planner import DeterministicWorkflowPlanner
from app.workflows.registry import DEFAULT_ACTION_REGISTRY


def _percentile(sorted_vals: list[float], pct: float) -> float:
    idx = min(len(sorted_vals) - 1, int(round((pct / 100.0) * (len(sorted_vals) - 1))))
    return sorted_vals[idx]


def run_benchmarks(iterations: int = 200) -> None:
    now = datetime.now(UTC)
    ctx = CurrentContext(
        user_id=uuid4(),
        email="bench@wayfold.example",
        full_name="Bench User",
        organization_id=uuid4(),
        organization_name="Meridian Commerce",
        organization_slug="spectov-ops",
        role=OrgRole.ADMIN,
    )
    planner = DeterministicWorkflowPlanner(DEFAULT_ACTION_REGISTRY)
    optimizer = WorkflowOptimizer(DEFAULT_ACTION_REGISTRY)

    intent = NormalizedIntent(
        intent_type=IntentType.COMPOUND_ANALYSIS,
        primary_objective="Analyze revenue, compare top 5 products, and investigate failures",
        sub_intents=[
            IntentType.FAILURE_INVESTIGATION,
            IntentType.GATEWAY_COMPARISON,
            IntentType.REVENUE_ANALYSIS,
            IntentType.PRODUCT_COMPARISON,
        ],
        period_start=now - timedelta(days=30),
        period_end=now,
        time_label="Last 30 days",
        ranking_metric=RankingMetric.REVENUE,
        ranking_limit=5,
        include_affected_customers=True,
        include_root_cause_evidence=True,
    )

    plan_times: list[float] = []
    for _ in range(iterations):
        t0 = time.perf_counter()
        planner.build_plan(intent, ctx)
        plan_times.append((time.perf_counter() - t0) * 1000)

    plan_times.sort()
    print(
        f"Deterministic Planner (Compound DAG, n={iterations}): "
        f"median={statistics.median(plan_times):.4f}ms, "
        f"p95={_percentile(plan_times, 95):.4f}ms"
    )

    for v_count in (4, 8, 12):
        steps = [
            WorkflowStepPlan(
                step_key=f"step_{i}",
                step_index=i,
                action_id="query_transactions" if i % 2 == 0 else "calculate_revenue",
                action_name="Bench Action",
                description="Bench",
                parameters={"idx": i},
                depends_on=[f"step_{i - 1}"] if i > 0 and i % 3 != 0 else [],
                input_artifacts=[],
                output_artifacts=[],
                risk_level="low",
                is_read_only=True,
            )
            for i in range(v_count)
        ]

        opt_times: list[float] = []
        topo_times: list[float] = []
        for _ in range(iterations):
            t0 = time.perf_counter()
            opt = optimizer.optimize(steps)
            t1 = time.perf_counter()
            validate_and_toposort(opt.steps, DEFAULT_ACTION_REGISTRY)
            t2 = time.perf_counter()
            opt_times.append((t1 - t0) * 1000)
            topo_times.append((t2 - t1) * 1000)

        opt_times.sort()
        topo_times.sort()
        print(
            f"Graph Size V={v_count:2d} (n={iterations}): "
            f"opt_median={statistics.median(opt_times):.4f}ms (p95={_percentile(opt_times, 95):.4f}ms), "
            f"topo_median={statistics.median(topo_times):.4f}ms (p95={_percentile(topo_times, 95):.4f}ms)"
        )


if __name__ == "__main__":
    run_benchmarks()
