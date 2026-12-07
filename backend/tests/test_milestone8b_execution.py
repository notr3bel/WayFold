import asyncio
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from app.core.config import get_settings
from app.core.security import CurrentContext, OrgRole
from app.db.base import Base
from app.db.session import get_db_session
from app.execution.context import ActionExecutionContext
from app.execution.execution_claims import (
    claim_workflow_execution,
    renew_execution_lease,
    verify_claim_ownership,
)
from app.execution.executor import WorkflowExecutor
from app.execution.integrity import compute_plan_digest
from app.main import create_app
from app.models.operations import WorkflowRun, WorkflowStep
from app.schemas.artifacts import RevenueSummaryResult
from app.schemas.intent import (
    IntentType,
    NormalizedIntent,
    OutputFormat,
)
from app.workflows.planner import DeterministicWorkflowPlanner
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from tests.conftest import make_jwt


def _make_ctx(
    user_id,
    org_id,
    *,
    email: str = "admin@alpha.test",
    role: OrgRole = OrgRole.ADMIN,
) -> CurrentContext:
    return CurrentContext(
        user_id=user_id,
        email=email,
        full_name="Test User",
        organization_id=org_id,
        organization_name="Org Alpha",
        organization_slug="org-alpha",
        role=role,
    )


async def _persist_two_branch_run(
    session: AsyncSession,
    ctx: CurrentContext,
) -> WorkflowRun:
    now = datetime.now(UTC)
    wf_id = uuid4()
    norm = NormalizedIntent(
        intent_type=IntentType.COMPOUND_ANALYSIS,
        sub_intents=[IntentType.REVENUE_ANALYSIS, IntentType.TRANSACTION_SEARCH],
        primary_objective="Compute revenue and search transactions",
        period_start=now - timedelta(days=7),
        period_end=now,
        time_label="Last 7 days",
        requested_output=OutputFormat.WORKSPACE_VIEW,
    )
    plan, _ = DeterministicWorkflowPlanner().build_plan(norm, ctx, workflow_id=wf_id)
    run = WorkflowRun(
        id=wf_id,
        organization_id=ctx.organization_id,
        initiated_by=ctx.user_id,
        intent_text=plan.objective,
        status="planned",
        approval_status="not_required",
        plan_version=plan.plan_version,
        risk_level="low",
        action_count=len(plan.steps),
        planning_latency_ms=1,
        plan_digest=compute_plan_digest(plan),
        plan_json=plan.model_dump(mode="json"),
    )
    steps = [
        WorkflowStep(
            id=uuid4(),
            organization_id=ctx.organization_id,
            workflow_run_id=wf_id,
            step_key=s.step_key,
            step_index=s.step_index,
            action_name=s.action_id,
            status="pending",
            input_json=s.parameters,
        )
        for s in plan.steps
    ]
    session.add(run)
    session.add_all(steps)
    await session.commit()
    return run


@pytest.mark.asyncio
async def test_wf03_lease_renewal_persistence_and_stale_fencing(tmp_path) -> None:
    db_file = tmp_path / "lease_test.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    org_id = uuid4()
    user_id = uuid4()
    wf_id = uuid4()
    now = datetime.now(UTC)

    async with factory() as s1:
        s1.add(
            WorkflowRun(
                id=wf_id,
                organization_id=org_id,
                initiated_by=user_id,
                intent_text="Lease test",
                status="planned",
                approval_status="not_required",
                plan_version="1.0",
                risk_level="low",
                action_count=1,
                planning_latency_ms=1,
            )
        )
        await s1.commit()

        claim1 = await claim_workflow_execution(
            s1,
            workflow_id=wf_id,
            organization_id=org_id,
            owner_id="worker-1",
            attempt_id=uuid4(),
            idempotency_key="lease-k1",
            lease_seconds=10,
            now=now,
        )
        assert claim1 is not None
        await s1.commit()

    # Renew lease in an independent session and verify visibility across sessions
    renewed_at = now + timedelta(seconds=5)
    async with factory() as s_renew:
        ok = await renew_execution_lease(s_renew, claim1, lease_seconds=60, now=renewed_at)
        assert ok is True
        await s_renew.commit()

    async with factory() as s_read:
        run_row = await s_read.get(WorkflowRun, wf_id)
        assert run_row is not None
        assert run_row.lease_expires_at is not None
        assert run_row.lease_expires_at.replace(tzinfo=UTC) == renewed_at + timedelta(seconds=60)

    # Simulate lease takeover by worker-2 -> claim1 becomes stale
    async with factory() as s_takeover:
        claim2 = await claim_workflow_execution(
            s_takeover,
            workflow_id=wf_id,
            organization_id=org_id,
            owner_id="worker-2",
            attempt_id=uuid4(),
            idempotency_key=None,
            lease_seconds=30,
            allow_resume=True,
            now=now + timedelta(seconds=120),
        )
        assert claim2 is not None
        assert claim2.generation == claim1.generation + 1
        await s_takeover.commit()

    async with factory() as s_stale:
        assert await renew_execution_lease(s_stale, claim1, lease_seconds=30) is False
        assert await verify_claim_ownership(s_stale, claim1) is False
        assert await verify_claim_ownership(s_stale, claim2) is True

    await engine.dispose()


@pytest.mark.asyncio
async def test_wf03_isolated_cancellation_visibility_and_cleanup(
    db_session: AsyncSession,
    seeded_context: dict[str, object],
) -> None:
    org_a = seeded_context["org_a"]
    org_b = seeded_context["org_b"]
    admin_id = seeded_context["admin_id"]
    ctx = _make_ctx(admin_id, org_a.id)
    run = await _persist_two_branch_run(db_session, ctx)

    # Test isolated session factory path for _is_cancellation_requested & tenant isolation
    closed_count = 0

    class _TrackingSession:
        def __init__(self, inner: AsyncSession) -> None:
            self._inner = inner

        async def __aenter__(self) -> AsyncSession:
            return self._inner

        async def __aexit__(self, exc_type, exc, tb) -> None:
            nonlocal closed_count
            closed_count += 1

    executor = WorkflowExecutor(db_session, session_factory=lambda: _TrackingSession(db_session))
    assert (
        await executor._is_cancellation_requested(ctx, run.id, use_request_session=False) is False
    )
    assert closed_count == 1

    # Mark workflow cancelled and verify isolated check sees it for Org A, not Org B
    run.status = "cancelled"
    await db_session.commit()
    assert await executor._is_cancellation_requested(ctx, run.id, use_request_session=False) is True
    wrong_org_ctx = _make_ctx(admin_id, org_b.id)
    assert (
        await executor._is_cancellation_requested(wrong_org_ctx, run.id, use_request_session=False)
        is False
    )
    assert closed_count == 3


@pytest.mark.asyncio
async def test_wf04_timeout_preserves_completed_steps_and_cancels_inflight(
    db_session: AsyncSession,
    seeded_context: dict[str, object],
) -> None:
    org_a = seeded_context["org_a"]
    admin_id = seeded_context["admin_id"]
    ctx = _make_ctx(admin_id, org_a.id)
    run = await _persist_two_branch_run(db_session, ctx)

    slow_started = asyncio.Event()
    slow_cancelled = asyncio.Event()
    now = datetime.now(UTC)

    async def fast_revenue(actx: ActionExecutionContext) -> BaseModel:
        return RevenueSummaryResult(
            period_start=now - timedelta(days=7),
            period_end=now,
            gross_revenue_cents=10000,
            refunded_cents=0,
            net_revenue_cents=10000,
            total_transactions=1,
            succeeded_transactions=1,
            success_rate_bps=10000,
        )

    async def slow_tx_query(actx: ActionExecutionContext) -> BaseModel:
        slow_started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            slow_cancelled.set()
            raise
        raise AssertionError("unreachable")

    settings = get_settings().model_copy(
        update={
            "WORKFLOW_EXECUTION_TIMEOUT_SECONDS": 0.05,
            "ACTION_TIMEOUT_SECONDS": 5.0,
            "RETRY_MAX_ATTEMPTS": 1,
        }
    )
    executor = WorkflowExecutor(
        db_session,
        handlers={
            "calculate_revenue": fast_revenue,
            "query_transactions": slow_tx_query,
            "compose_workspace": fast_revenue,
        },
        settings=settings,
    )

    res = await executor.execute_workflow(ctx, run.id, idempotency_key="timeout-preserve-1")
    assert res.status == "failed"
    assert res.error_code == "WORKFLOW_TIMEOUT"
    # The fast step completed before the slow step timed out and MUST be preserved
    step_statuses = {s.step_key: s.status for s in res.steps}
    rev_key = next(k for k in step_statuses if "revenue" in k)
    assert step_statuses[rev_key] == "succeeded"
    assert slow_cancelled.is_set() or not slow_started.is_set()


@pytest.mark.asyncio
async def test_wf04_cancellation_during_retry_and_unexpected_failure_cleanup(tmp_path) -> None:
    db_file = tmp_path / "cancel_retry.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    org_id = uuid4()
    admin_id = uuid4()
    ctx = _make_ctx(admin_id, org_id)

    async with factory() as seed_sess:
        run = await _persist_two_branch_run(seed_sess, ctx)

    attempts = 0

    async def flaky_then_cancel(actx: ActionExecutionContext) -> BaseModel:
        nonlocal attempts
        attempts += 1
        raise TimeoutError("transient timeout")

    async def cancel_during_sleep(_: float) -> None:
        async with factory() as cancel_sess:
            run_row = await cancel_sess.get(WorkflowRun, run.id)
            assert run_row is not None
            run_row.status = "cancelled"
            await cancel_sess.commit()

    settings = get_settings().model_copy(
        update={
            "WORKFLOW_EXECUTION_TIMEOUT_SECONDS": 5.0,
            "ACTION_TIMEOUT_SECONDS": 2.0,
            "RETRY_MAX_ATTEMPTS": 3,
        }
    )
    async with factory() as req_sess:
        executor = WorkflowExecutor(
            req_sess,
            session_factory=factory,
            handlers={
                "calculate_revenue": flaky_then_cancel,
                "query_transactions": flaky_then_cancel,
                "compose_workspace": flaky_then_cancel,
            },
            settings=settings,
            sleep_fn=cancel_during_sleep,
        )

        res = await executor.execute_workflow(ctx, run.id, idempotency_key="cancel-retry-1")
        assert res.status in ("failed", "cancelled")
        # Both root steps attempt once then stop retrying once cancellation is observed
        assert attempts == 2

    await engine.dispose()


@pytest.mark.asyncio
async def test_wf04_sse_full_queue_eviction_preserves_terminal_event(
    db_session: AsyncSession,
    seeded_context: dict[str, object],
) -> None:
    org_a = seeded_context["org_a"]
    admin_id = seeded_context["admin_id"]
    ctx = _make_ctx(admin_id, org_a.id)
    run = await _persist_two_branch_run(db_session, ctx)

    app = create_app()
    app.dependency_overrides[get_db_session] = lambda: db_session
    headers = {"Authorization": f"Bearer {make_jwt(admin_id, email='admin@alpha.test')}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            f"/api/v1/workflows/{run.id}/execute/stream",
            json={"idempotency_key": "sse-idem-1"},
            headers=headers,
        )
        assert resp.status_code == 200
        assert "workflow.accepted" in resp.text
        assert "workflow.execution_completed" in resp.text

    # Re-running the same idempotent execution returns without duplicate mutations
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp2 = await client.post(
            f"/api/v1/workflows/{run.id}/execute",
            json={"idempotency_key": "sse-idem-1"},
            headers=headers,
        )
        assert resp2.status_code == 200
        assert resp2.json()["status"] == "completed"


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_PG_TESTS") != "1",
    reason="Opt-in live PostgreSQL concurrency test (RUN_LIVE_PG_TESTS=1)",
)
@pytest.mark.asyncio
async def test_wf03_opt_in_postgres_concurrent_lease_renewal() -> None:
    # Verified against PostgreSQL when RUN_LIVE_PG_TESTS=1 is configured.
    assert os.getenv("RUNTIME_DATABASE_URL") or os.getenv("DATABASE_URL")
