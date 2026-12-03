from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from app.core.config import Settings
from app.core.exceptions import AuthorizationError
from app.core.security import CurrentContext, OrgRole
from app.execution.benchmark_service import (
    compute_interaction_reduction_pct,
    summarize_durations,
)
from app.execution.checkpoints import compute_params_digest, is_checkpoint_reusable
from app.execution.context import ActionExecutionContext
from app.execution.errors import ActionExecutionError, ActionTimeoutError, ExecutionConflictError
from app.execution.execution_claims import claim_workflow_execution, verify_claim_ownership
from app.execution.executor import WorkflowExecutor
from app.execution.failure_classifier import FailureCategory, classify_exception
from app.execution.handlers import ACTION_HANDLERS, handle_generate_report
from app.execution.integrity import compute_plan_digest
from app.execution.recovery_policies import validate_workflow_transition
from app.models.commerce import Customer, Transaction
from app.models.operations import Report, WorkflowRun, WorkflowStep
from app.models.organization import Organization, OrganizationMembership, Profile
from app.schemas.intent import IntentType, NormalizedIntent, OutputFormat
from app.schemas.workflow import DemoFaultConfigRequest
from app.services.audit_service import AuditService, sanitize_audit_metadata
from app.workflows.planner import DeterministicWorkflowPlanner
from app.workflows.registry import DEFAULT_ACTION_REGISTRY
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload


async def _noop_sleep(_seconds: float) -> None:
    return None


async def _seed_org_and_user(
    session: AsyncSession,
    *,
    role: OrgRole = OrgRole.ADMIN,
    slug: str = "spectov-ops",
) -> tuple[CurrentContext, Customer]:
    org_id = uuid4()
    user_id = uuid4()
    org = Organization(id=org_id, name="Meridian Commerce", slug=slug)
    prof = Profile(id=user_id, email=f"{role.value.lower()}@wayfold.example", full_name="Test User")
    mem = OrganizationMembership(organization_id=org_id, user_id=user_id, role=role.value)
    cust = Customer(
        id=uuid4(),
        organization_id=org_id,
        name="Acme Corp",
        email="acme@example.com",
        country="US",
        segment="enterprise",
    )
    session.add_all([org, prof, mem, cust])
    now = datetime.now(UTC)
    for i in range(6):
        session.add(
            Transaction(
                id=uuid4(),
                organization_id=org_id,
                customer_id=cust.id,
                reference=f"TX-M5-{i}",
                status="failed" if i < 2 else "succeeded",
                amount_cents=15000 + i * 1000,
                currency="USD",
                payment_method="card",
                payment_gateway="PayPulse Gateway" if i < 2 else "Stripe",
                failure_code="GATEWAY_TIMEOUT" if i < 2 else None,
                failure_reason="Gateway read timeout" if i < 2 else None,
                occurred_at=now - timedelta(days=1, hours=i),
            )
        )
    await session.flush()
    ctx = CurrentContext(
        user_id=user_id,
        email=prof.email,
        full_name="Test User",
        organization_id=org_id,
        organization_name="Meridian Commerce",
        organization_slug=slug,
        role=role,
    )
    return ctx, cust


async def _create_planned_run(
    session: AsyncSession,
    ctx: CurrentContext,
    intent_type: IntentType = IntentType.FAILURE_INVESTIGATION,
    *,
    requires_approval_report: bool = False,
) -> WorkflowRun:
    now = datetime.now(UTC)
    norm = NormalizedIntent(
        intent_type=intent_type,
        primary_objective="Investigate failed transactions",
        period_start=now - timedelta(days=7),
        period_end=now,
        time_label="last 7 days",
        requested_output=OutputFormat.SUMMARY_REPORT
        if requires_approval_report
        else OutputFormat.WORKSPACE_VIEW,
        include_affected_customers=True,
        include_root_cause_evidence=True,
    )
    planner = DeterministicWorkflowPlanner()
    wf_id = uuid4()
    detail, _ = planner.build_plan(norm, ctx, workflow_id=wf_id)
    run = WorkflowRun(
        id=wf_id,
        organization_id=ctx.organization_id,
        initiated_by=ctx.user_id,
        intent_text=detail.objective,
        status="planned",
        plan_version=detail.plan_version,
        plan_digest=compute_plan_digest(detail),
        risk_level=detail.risk_level,
        action_count=len(detail.steps),
        plan_json=detail.model_dump(mode="json"),
        approval_status="approved" if detail.requires_approval else "not_required",
    )
    session.add(run)
    for sp in detail.steps:
        session.add(
            WorkflowStep(
                organization_id=ctx.organization_id,
                workflow_run_id=wf_id,
                step_index=sp.step_index,
                step_key=sp.step_key,
                action_name=sp.action_id,
                status="pending",
                risk_level=sp.risk_level,
                depends_on_json=sp.depends_on,
                input_json=sp.parameters,
            )
        )
    await session.flush()
    reloaded = (
        await session.execute(
            select(WorkflowRun)
            .options(selectinload(WorkflowRun.steps))
            .where(WorkflowRun.id == wf_id)
        )
    ).scalar_one()
    return reloaded


def test_failure_classification_and_sanitization() -> None:
    wf_id = uuid4()
    timeout_cls = classify_exception(
        ActionTimeoutError("query_transactions", 10.0),
        action_id="query_transactions",
        workflow_id=wf_id,
        step_key="step_0",
        attempt=1,
    )
    assert timeout_cls.category == FailureCategory.TRANSIENT_TIMEOUT
    assert timeout_cls.retryable is True

    auth_cls = classify_exception(
        AuthorizationError("Denied"),
        action_id="generate_report",
        workflow_id=wf_id,
        step_key="step_1",
        attempt=1,
    )
    assert auth_cls.category == FailureCategory.AUTHORIZATION_DENIED
    assert auth_cls.retryable is False

    unknown_cls = classify_exception(
        RuntimeError("postgresql://secret_user:secret_pass@db.internal/prod"),
        action_id="query_transactions",
        workflow_id=wf_id,
        step_key="step_0",
        attempt=1,
    )
    assert unknown_cls.category == FailureCategory.INTERNAL_ERROR
    assert unknown_cls.retryable is False
    assert "secret_pass" not in unknown_cls.message


def test_production_rejects_demo_failure_injection() -> None:
    with pytest.raises(ValueError, match="ENABLE_DEMO_FAILURE_INJECTION"):
        Settings(
            ENVIRONMENT="production",
            RUNTIME_DATABASE_URL="postgresql+asyncpg://wayfold_runtime:pw@localhost:5432/db",
            SUPABASE_URL="https://example.supabase.co",
            ENABLE_DEMO_FAILURE_INJECTION=True,
        )


def test_benchmark_math_and_metadata_sanitization() -> None:
    assert compute_interaction_reduction_pct(10, 3) == 70.0
    med, p95 = summarize_durations([10.0, 20.0, 30.0, 40.0, 100.0])
    assert med == 30.0
    assert p95 == 100.0
    cleaned = sanitize_audit_metadata({"access_token": "secret-jwt", "step": "ok"})
    assert cleaned["access_token"] == "[REDACTED]"
    assert cleaned["step"] == "ok"


def test_illegal_workflow_state_transition_rejected() -> None:
    with pytest.raises(ExecutionConflictError):
        validate_workflow_transition("cancelled", "running")
    with pytest.raises(ExecutionConflictError):
        validate_workflow_transition("completed", "recovering")


async def test_transient_retry_recovery_and_audit_timeline(db_session: AsyncSession) -> None:
    ctx, _ = await _seed_org_and_user(db_session)
    run = await _create_planned_run(db_session, ctx)

    attempts = {"n": 0}
    orig = ACTION_HANDLERS["query_transactions"]

    async def flaky(actx: ActionExecutionContext):
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise ActionTimeoutError("query_transactions", 10.0)
        return await orig(actx)

    handlers = dict(ACTION_HANDLERS)
    handlers["query_transactions"] = flaky
    executor = WorkflowExecutor(
        db_session, handlers=handlers, sleep_fn=_noop_sleep, jitter_fn=lambda _: 0.0
    )
    res = await executor.execute_workflow(ctx, run.id)
    assert res.status == "completed"
    assert res.recovery_summary is not None
    assert res.recovery_summary["recovered"] is True
    assert res.recovery_summary["retry_attempts"] == 1
    assert res.steps[0].attempt_count == 2

    audit_svc = AuditService(db_session)
    timeline = await audit_svc.get_workflow_audit(ctx, run.id)
    assert len(timeline) >= 2


async def test_retry_exhaustion_and_deadline_enforcement(db_session: AsyncSession) -> None:
    ctx, _ = await _seed_org_and_user(db_session)
    run = await _create_planned_run(db_session, ctx)

    async def always_timeout(_actx: ActionExecutionContext):
        raise ActionTimeoutError("query_transactions", 10.0)

    handlers = dict(ACTION_HANDLERS)
    handlers["query_transactions"] = always_timeout
    executor = WorkflowExecutor(
        db_session, handlers=handlers, sleep_fn=_noop_sleep, jitter_fn=lambda _: 0.0
    )
    res = await executor.execute_workflow(ctx, run.id)
    assert res.status == "failed"
    assert res.steps[0].attempt_count == 3
    assert all(s.status == "skipped" for s in res.steps[1:])


async def test_registered_fallback_execution(db_session: AsyncSession) -> None:
    ctx, _ = await _seed_org_and_user(db_session)
    run = await _create_planned_run(db_session, ctx)

    async def broken_events(_actx: ActionExecutionContext):
        raise ActionExecutionError("SIMULATED_FALLBACK_TRIGGER", "Event stream unavailable")

    handlers = dict(ACTION_HANDLERS)
    handlers["analyze_failures"] = broken_events
    executor = WorkflowExecutor(
        db_session, handlers=handlers, sleep_fn=_noop_sleep, jitter_fn=lambda _: 0.0
    )
    res = await executor.execute_workflow(ctx, run.id)
    assert res.status == "completed"
    assert res.recovery_summary is not None
    assert res.recovery_summary["fallback_count"] == 1
    analyze_step = next(s for s in res.steps if s.action_id == "analyze_failures")
    assert analyze_step.recovery_metadata is not None
    assert analyze_step.recovery_metadata["fallback_action_id"] == "analyze_failures_fallback"
    assert analyze_step.output_artifact is not None
    assert analyze_step.output_artifact["fallback_used"] is True


async def test_interrupted_workflow_resumption_and_checkpoint_reuse(
    db_session: AsyncSession,
) -> None:
    ctx, _ = await _seed_org_and_user(db_session)
    run = await _create_planned_run(db_session, ctx)

    # Simulate step_0 succeeded & persisted, workflow interrupted
    first_step = next(s for s in run.steps if s.step_index == 0)
    actx = ActionExecutionContext(
        user_ctx=ctx,
        workflow_id=run.id,
        step_key=first_step.step_key,
        session=db_session,
        parameters=first_step.input_json or {},
        upstream_artifacts={},
        objective=run.intent_text,
        intent_type="FAILURE_INVESTIGATION",
        time_label="last 7 days",
    )
    art = await ACTION_HANDLERS[first_step.action_name](actx)
    first_step.status = "succeeded"
    first_step.verification_status = "passed"
    first_step.completed_at = datetime.now(UTC)
    first_step.output_json = art.model_dump(mode="json")
    first_step.params_digest = compute_params_digest(first_step.input_json or {})
    run.status = "interrupted"
    await db_session.flush()

    calls = {"step0": 0}
    orig = ACTION_HANDLERS[first_step.action_name]

    async def spy_step0(a: ActionExecutionContext):
        calls["step0"] += 1
        return await orig(a)

    handlers = dict(ACTION_HANDLERS)
    handlers[first_step.action_name] = spy_step0
    executor = WorkflowExecutor(
        db_session, handlers=handlers, sleep_fn=_noop_sleep, jitter_fn=lambda _: 0.0
    )
    res = await executor.resume_workflow(ctx, run.id)
    assert res.status == "completed"
    assert calls["step0"] == 0  # Reused verified checkpoint!
    assert res.recovery_summary is not None
    assert res.recovery_summary["checkpoint_reuse_count"] == 1


async def test_atomic_claim_and_stale_owner_fencing(db_session: AsyncSession) -> None:
    ctx, _ = await _seed_org_and_user(db_session)
    run = await _create_planned_run(db_session, ctx)

    claim1 = await claim_workflow_execution(
        db_session,
        workflow_id=run.id,
        organization_id=ctx.organization_id,
        owner_id="worker-1",
        attempt_id=uuid4(),
        idempotency_key="k1",
        lease_seconds=30,
    )
    assert claim1 is not None

    # Concurrent second claim fails while lease is active
    claim2 = await claim_workflow_execution(
        db_session,
        workflow_id=run.id,
        organization_id=ctx.organization_id,
        owner_id="worker-2",
        attempt_id=uuid4(),
        idempotency_key="k1",
        lease_seconds=30,
    )
    assert claim2 is None

    # Simulate lease expiry & takeover by worker-2
    claim_takeover = await claim_workflow_execution(
        db_session,
        workflow_id=run.id,
        organization_id=ctx.organization_id,
        owner_id="worker-2",
        attempt_id=uuid4(),
        idempotency_key=None,
        lease_seconds=30,
        allow_resume=True,
        now=datetime.now(UTC) + timedelta(minutes=5),
    )
    assert claim_takeover is not None
    assert claim_takeover.generation > claim1.generation
    assert await verify_claim_ownership(db_session, claim1) is False
    assert await verify_claim_ownership(db_session, claim_takeover) is True


async def test_idempotent_report_reconciliation_and_conflict_rejection(
    db_session: AsyncSession,
) -> None:
    ctx, _ = await _seed_org_and_user(db_session)
    wf_id = uuid4()
    now = datetime.now(UTC)
    params1 = {
        "report_type": "revenue_summary",
        "start_date": (now - timedelta(days=30)).isoformat(),
        "end_date": now.isoformat(),
    }
    actx1 = ActionExecutionContext(
        user_ctx=ctx,
        workflow_id=wf_id,
        step_key="step_2",
        session=db_session,
        parameters=params1,
        upstream_artifacts={},
        objective="Generate report",
        intent_type="REPORT_GENERATION",
        time_label="last 30 days",
    )
    r1 = await handle_generate_report(actx1)
    assert r1.created_new is True

    r2 = await handle_generate_report(actx1)
    assert r2.created_new is False
    assert r2.report_id == r1.report_id

    count = int(
        (
            await db_session.execute(
                select(func.count(Report.id)).where(Report.organization_id == ctx.organization_id)
            )
        ).scalar_one()
    )
    assert count == 1

    # Conflicting parameters with same idempotency key must be rejected
    actx_conflict = ActionExecutionContext(
        user_ctx=ctx,
        workflow_id=wf_id,
        step_key="step_2",
        session=db_session,
        parameters={**params1, "report_type": "gateway_health"},
        upstream_artifacts={},
        objective="Generate report",
        intent_type="REPORT_GENERATION",
        time_label="last 30 days",
    )
    with pytest.raises(ActionExecutionError, match="conflicting parameters"):
        await handle_generate_report(actx_conflict)


async def test_demo_fault_authorization_and_audit_rbac(db_session: AsyncSession) -> None:
    viewer_ctx, _ = await _seed_org_and_user(db_session, role=OrgRole.VIEWER)
    run = await _create_planned_run(
        db_session, viewer_ctx, intent_type=IntentType.TRANSACTION_SEARCH
    )

    settings = Settings(
        ENVIRONMENT="test",
        DATABASE_URL="sqlite+aiosqlite:///./test.db",
        SUPABASE_URL="https://example.supabase.co",
        ENABLE_DEMO_FAILURE_INJECTION=True,
    )
    executor = WorkflowExecutor(db_session, settings=settings)
    with pytest.raises(AuthorizationError):
        await executor.execute_workflow(
            viewer_ctx,
            run.id,
            demo_fault_injection=DemoFaultConfigRequest(
                step_key=run.steps[0].step_key,
                scenario="transient_timeout",
            ),
        )

    # Tampered checkpoint output_json rejected
    step = run.steps[0]
    step.status = "succeeded"
    step.verification_status = "passed"
    step.completed_at = datetime.now(UTC)
    step.output_json = {"artifact_type": "transaction_set", "bad": "data"}
    reusable, _, reason = is_checkpoint_reusable(
        step,
        executor._validate_plan_integrity(viewer_ctx, run).steps[0],
        action=DEFAULT_ACTION_REGISTRY.require(step.action_name),
        workflow_id=run.id,
        organization_id=viewer_ctx.organization_id,
        now=datetime.now(UTC),
        default_freshness_seconds=3600,
    )
    assert reusable is False
    assert reason == "artifact_schema_invalid"


async def test_upstream_invalidation_and_permanent_failure_not_resumable(
    db_session: AsyncSession,
) -> None:
    ctx, _ = await _seed_org_and_user(db_session)
    run = await _create_planned_run(db_session, ctx)

    # Mark step_0 stale (>2h old) and step_1 fresh: step_1 must NOT reuse its checkpoint when step_0 is stale
    now = datetime.now(UTC)
    step0 = next(s for s in run.steps if s.step_index == 0)
    step1 = next(s for s in run.steps if s.step_index == 1)
    actx0 = ActionExecutionContext(
        user_ctx=ctx,
        workflow_id=run.id,
        step_key=step0.step_key,
        session=db_session,
        parameters=step0.input_json or {},
        upstream_artifacts={},
        objective=run.intent_text,
        intent_type="FAILURE_INVESTIGATION",
        time_label="last 7 days",
    )
    art0 = await ACTION_HANDLERS[step0.action_name](actx0)
    step0.status = "succeeded"
    step0.verification_status = "passed"
    step0.completed_at = now - timedelta(hours=3)
    step0.output_json = art0.model_dump(mode="json")
    step0.params_digest = compute_params_digest(step0.input_json or {})

    actx1 = ActionExecutionContext(
        user_ctx=ctx,
        workflow_id=run.id,
        step_key=step1.step_key,
        session=db_session,
        parameters=step1.input_json or {},
        upstream_artifacts={"transaction_set": art0},
        objective=run.intent_text,
        intent_type="FAILURE_INVESTIGATION",
        time_label="last 7 days",
    )
    art1 = await ACTION_HANDLERS[step1.action_name](actx1)
    step1.status = "succeeded"
    step1.verification_status = "passed"
    step1.completed_at = now
    step1.output_json = art1.model_dump(mode="json")
    step1.params_digest = compute_params_digest(step1.input_json or {})
    run.status = "interrupted"
    await db_session.flush()

    calls = {"step1": 0}
    orig1 = ACTION_HANDLERS[step1.action_name]

    async def spy1(a: ActionExecutionContext):
        calls["step1"] += 1
        return await orig1(a)

    handlers = dict(ACTION_HANDLERS)
    handlers[step1.action_name] = spy1
    ex = WorkflowExecutor(
        db_session, handlers=handlers, sleep_fn=_noop_sleep, jitter_fn=lambda _: 0.0
    )
    res = await ex.resume_workflow(ctx, run.id)
    assert res.status == "completed"
    assert calls["step1"] == 1  # Dependent step re-executed because upstream step_0 was stale!

    # Permanent authorization failure cannot be resumed
    run2 = await _create_planned_run(db_session, ctx)
    run2.status = "failed"
    run2.error_code = "AUTHORIZATION_DENIED"
    await db_session.flush()
    with pytest.raises(ExecutionConflictError, match="Permanent failure"):
        await ex.resume_workflow(ctx, run2.id)


async def test_permanent_failure_ineligible_and_downstream_interruption_checkpoint_reuse(
    db_session: AsyncSession,
) -> None:
    ctx, _ = await _seed_org_and_user(db_session)
    settings = Settings(
        ENVIRONMENT="test",
        DATABASE_URL="sqlite+aiosqlite:///./test.db",
        SUPABASE_URL="https://example.supabase.co",
        ENABLE_DEMO_FAILURE_INJECTION=True,
    )
    ex = WorkflowExecutor(
        db_session, settings=settings, sleep_fn=_noop_sleep, jitter_fn=lambda _: 0.0
    )

    # 1. SIMULATED_PERMANENT_FAILURE -> can_resume is False & direct resume_workflow rejected
    run_perm = await _create_planned_run(db_session, ctx)
    res_perm = await ex.execute_workflow(
        ctx,
        run_perm.id,
        demo_fault_injection=DemoFaultConfigRequest(
            step_key=run_perm.steps[0].step_key,
            scenario="permanent_failure",
        ),
    )
    assert res_perm.status == "failed"
    assert res_perm.error_code == "SIMULATED_PERMANENT_FAILURE"
    assert res_perm.can_resume is False
    assert res_perm.recovery_ineligibility_reason is not None
    with pytest.raises(ExecutionConflictError, match="SIMULATED_PERMANENT_FAILURE"):
        await ex.resume_workflow(ctx, run_perm.id)

    # 2. Downstream simulated_interruption at compose_workspace -> upstream 3 steps checkpointed & reused on resume
    run_int = await _create_planned_run(db_session, ctx)
    compose_step = next(s for s in run_int.steps if s.action_name == "compose_workspace")
    res_int = await ex.execute_workflow(
        ctx,
        run_int.id,
        demo_fault_injection=DemoFaultConfigRequest(
            step_key=compose_step.step_key,
            scenario="simulated_interruption",
        ),
    )
    assert res_int.status == "interrupted"
    assert res_int.can_resume is True
    assert sum(1 for s in res_int.steps if s.status == "succeeded") == 3

    res_resumed = await ex.resume_workflow(ctx, run_int.id)
    assert res_resumed.status == "completed"
    assert res_resumed.recovery_summary is not None
    assert res_resumed.recovery_summary["checkpoint_reuse_count"] == 3
