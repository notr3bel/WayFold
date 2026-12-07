from __future__ import annotations

import os
from uuid import UUID, uuid4

import pytest
from app.core.config import Settings
from app.core.exceptions import NotFoundError
from app.core.security import CurrentContext, OrgRole
from app.db.session import create_engine_from_settings, set_rls_tenant_context, set_rls_user_context
from app.execution.context import ActionExecutionContext
from app.execution.execution_claims import claim_workflow_execution, renew_execution_lease
from app.execution.executor import WorkflowExecutor
from app.execution.handlers import ACTION_HANDLERS
from app.intelligence.context_resolver import apply_source_context, load_trusted_source_context
from app.intelligence.normalization import IntentNormalizer
from app.models.operations import AuditLog, Report
from app.models.organization import Profile
from app.repositories.auth_repo import AuthRepository
from app.repositories.workflow_repository import WorkflowRepository
from app.schemas.intent import (
    CompiledIntent,
    IntentType,
    OutputFormat,
    RankingMetric,
    RelativeTimePreset,
)
from app.schemas.workflow import DemoFaultConfigRequest
from app.services.audit_service import AuditService
from app.workflows.planner import DeterministicWorkflowPlanner
from dotenv import dotenv_values
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_PG_TESTS") != "1",
    reason="Opt-in isolated PostgreSQL closure tests require RUN_LIVE_PG_TESTS=1",
)


def _load_pg_settings() -> Settings:
    pg_admin = os.getenv("TEST_POSTGRES_URL")
    pg_runtime = os.getenv("TEST_RUNTIME_POSTGRES_URL") or os.getenv("RUNTIME_DATABASE_URL")
    if pg_admin and pg_runtime:
        return Settings(
            ENVIRONMENT="development",
            DATABASE_URL=pg_admin,
            RUNTIME_DATABASE_URL=pg_runtime,
            SUPABASE_URL=os.getenv("SUPABASE_URL") or "https://example.supabase.co",
            ENABLE_DEMO_FAILURE_INJECTION=True,
        )
    return Settings(_env_file=".env")


async def _resolve_admin_id(pg_admin_url: str, email: str = "admin@wayfold.example") -> UUID:
    engine = create_engine_from_settings(
        Settings(
            ENVIRONMENT="development",
            DATABASE_URL=pg_admin_url,
            RUNTIME_DATABASE_URL=pg_admin_url,
            SUPABASE_URL="https://example.supabase.co",
        )
    )
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            return (
                await session.execute(select(Profile.id).where(Profile.email == email))
            ).scalar_one()
    finally:
        await engine.dispose()


async def _build_runtime_ctx(
    factory: async_sessionmaker[AsyncSession], user_id: UUID
) -> CurrentContext:
    async with factory() as session:
        await set_rls_user_context(session, user_id)
        resolved = await AuthRepository(session).get_user_membership_context(user_id=user_id)
        assert resolved is not None
        profile, membership, org = resolved
        await session.commit()
        return CurrentContext(
            user_id=profile.id,
            email=profile.email,
            full_name=profile.full_name,
            organization_id=org.id,
            organization_name=org.name,
            organization_slug=org.slug,
            role=OrgRole(membership.role),
        )


@pytest.mark.asyncio
async def test_pg_lease_renewal_fencing_and_cancellation() -> None:
    settings = _load_pg_settings()
    env_vals = dotenv_values(".env")
    admin_url = os.getenv("TEST_POSTGRES_URL") or str(env_vals.get("DATABASE_URL"))
    assert "127.0.0.1" in (settings.RUNTIME_DATABASE_URL or "") or "localhost" in (
        settings.RUNTIME_DATABASE_URL or ""
    )
    admin_uid = await _resolve_admin_id(admin_url)
    engine = create_engine_from_settings(settings)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        ctx = await _build_runtime_ctx(factory, admin_uid)
        compiled = CompiledIntent(
            intent_type=IntentType.REVENUE_ANALYSIS,
            primary_objective="Check revenue for lease renewal test",
            time_preset=RelativeTimePreset.LAST_7_DAYS,
        )
        async with factory() as s:
            await set_rls_tenant_context(s, ctx.user_id, ctx.organization_id)
            norm = await IntentNormalizer(s).normalize(compiled, ctx.organization_id)
            assert norm.intent is not None
            plan, _ = DeterministicWorkflowPlanner().build_plan(norm.intent, ctx)
            await WorkflowRepository(s).create_workflow_plan(ctx, plan)
            await s.commit()

        # Claim + renew in isolated sessions + reject stale generation
        async with factory() as s1:
            await set_rls_tenant_context(s1, ctx.user_id, ctx.organization_id)
            claim1 = await claim_workflow_execution(
                s1,
                workflow_id=plan.workflow_id,
                organization_id=ctx.organization_id,
                owner_id=f"worker-{ctx.user_id}",
                attempt_id=uuid4(),
                idempotency_key=f"pg-lease-{uuid4().hex[:8]}",
                lease_seconds=30,
            )
            assert claim1 is not None
            await s1.commit()

        async with factory() as s2:
            await set_rls_tenant_context(s2, ctx.user_id, ctx.organization_id)
            assert await renew_execution_lease(s2, claim1, lease_seconds=60) is True
            stale_claim = claim1.__class__(
                workflow_id=claim1.workflow_id,
                organization_id=claim1.organization_id,
                owner_id=claim1.owner_id,
                generation=claim1.generation - 1,
                attempt_id=claim1.attempt_id,
                lease_expires_at=claim1.lease_expires_at,
            )
            assert await renew_execution_lease(s2, stale_claim, lease_seconds=60) is False
            await s2.commit()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_pg_wf05_audit_outcome_filtering_over_500_rows() -> None:
    settings = _load_pg_settings()
    env_vals = dotenv_values(".env")
    admin_url = os.getenv("TEST_POSTGRES_URL") or str(env_vals.get("DATABASE_URL"))
    admin_uid = await _resolve_admin_id(admin_url)
    engine = create_engine_from_settings(settings)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    marker = f"wf05-pg-{uuid4().hex[:8]}"
    try:
        ctx = await _build_runtime_ctx(factory, admin_uid)
        async with factory() as s:
            await set_rls_tenant_context(s, ctx.user_id, ctx.organization_id)
            logs = [
                AuditLog(
                    organization_id=ctx.organization_id,
                    actor_user_id=ctx.user_id,
                    action=f"workflow.planned.{marker}",
                    resource_type="workflow_run",
                    resource_id=str(uuid4()),
                    metadata_json={"recovered": False, "marker": marker},
                )
                for _ in range(520)
            ] + [
                AuditLog(
                    organization_id=ctx.organization_id,
                    actor_user_id=ctx.user_id,
                    action=f"workflow.execution_completed.{marker}",
                    resource_type="workflow_run",
                    resource_id=str(uuid4()),
                    metadata_json={"recovered": True, "marker": marker},
                )
                for _ in range(15)
            ]
            s.add_all(logs)
            await s.commit()

        async with factory() as s2:
            await set_rls_tenant_context(s2, ctx.user_id, ctx.organization_id)
            svc = AuditService(s2)
            res = await svc.list_audit_logs(
                ctx,
                action=marker,
                outcome="success",
                page=1,
                page_size=50,
            )
            assert res.total == 15
            assert len(res.items) == 15
            assert all(item.outcome == "success" for item in res.items)
            # Also verify warning outcome with JSON recovered=True predicate doesn't error on Postgres
            res_warn = await svc.list_audit_logs(
                ctx,
                action=marker,
                outcome="warning",
                page=1,
                page_size=50,
            )
            assert res_warn.total == 0
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_pg_contextual_product_comparison_exact_inheritance() -> None:
    settings = _load_pg_settings()
    env_vals = dotenv_values(".env")
    admin_url = os.getenv("TEST_POSTGRES_URL") or str(env_vals.get("DATABASE_URL"))
    admin_uid = await _resolve_admin_id(admin_url)
    engine = create_engine_from_settings(settings)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        ctx = await _build_runtime_ctx(factory, admin_uid)
        planner = DeterministicWorkflowPlanner()

        # 1. Original: Compare the top three products by revenue
        c1 = CompiledIntent(
            intent_type=IntentType.PRODUCT_COMPARISON,
            primary_objective="Compare the top three products by revenue.",
            time_preset=RelativeTimePreset.LAST_30_DAYS,
            ranking_metric=RankingMetric.REVENUE,
            ranking_limit=3,
        )
        async with factory() as s:
            await set_rls_tenant_context(s, ctx.user_id, ctx.organization_id)
            n1 = await IntentNormalizer(s).normalize(c1, ctx.organization_id)
            assert n1.intent is not None
            p1, _ = planner.build_plan(n1.intent, ctx)
            await WorkflowRepository(s).create_workflow_plan(ctx, p1)
            await s.commit()

        async with factory() as s:
            await set_rls_tenant_context(s, ctx.user_id, ctx.organization_id)
            ex = WorkflowExecutor(s, session_factory=factory, settings=settings)
            e1 = await ex.execute_workflow(ctx, p1.workflow_id)
            assert e1.status == "completed"
            await s.commit()

        async with factory() as s:
            await set_rls_tenant_context(s, ctx.user_id, ctx.organization_id)
            ws1 = await WorkflowExecutor(s, session_factory=factory).get_adaptive_workspace(
                ctx, p1.workflow_id
            )
            orig_ids = [
                item["product_id"] for item in ws1.artifacts["product_comparison"]["products"]
            ]
            assert len(orig_ids) == 3
            assert len(set(orig_ids)) == 3

        # 2. Follow-up: Compare these exact same three products by revenue over the last 7 days
        c2 = CompiledIntent(
            intent_type=IntentType.PRODUCT_COMPARISON,
            primary_objective="Compare these exact same three products by revenue over the last 7 days.",
            time_preset=RelativeTimePreset.LAST_7_DAYS,
            ranking_metric=RankingMetric.REVENUE,
            ranking_limit=3,
        )
        async with factory() as s:
            await set_rls_tenant_context(s, ctx.user_id, ctx.organization_id)
            src_ctx = await load_trusted_source_context(WorkflowRepository(s), ctx, p1.workflow_id)
            n2_raw = await IntentNormalizer(s).normalize(c2, ctx.organization_id)
            n2, _ = apply_source_context(n2_raw, c2.primary_objective, c2, src_ctx)
            assert n2.status == "normalized" and n2.intent is not None
            p2, _ = planner.build_plan(n2.intent, ctx)
            await WorkflowRepository(s).create_workflow_plan(ctx, p2)
            await s.commit()

        async with factory() as s:
            await set_rls_tenant_context(s, ctx.user_id, ctx.organization_id)
            e2 = await WorkflowExecutor(
                s, session_factory=factory, settings=settings
            ).execute_workflow(ctx, p2.workflow_id)
            assert e2.status == "completed"
            await s.commit()

        async with factory() as s:
            await set_rls_tenant_context(s, ctx.user_id, ctx.organization_id)
            ws2 = await WorkflowExecutor(s, session_factory=factory).get_adaptive_workspace(
                ctx, p2.workflow_id
            )
            follow_ids = [
                item["product_id"] for item in ws2.artifacts["product_comparison"]["products"]
            ]
            assert len(follow_ids) == 3
            assert set(follow_ids) == set(orig_ids)
            assert p2.normalized_intent.time_label == "Last 7 days"

        # 3. Cross-tenant source_workflow_id denied
        wrong_ctx = CurrentContext(
            user_id=ctx.user_id,
            email=ctx.email,
            full_name=ctx.full_name,
            organization_id=uuid4(),
            organization_name="Other",
            organization_slug="other",
            role=OrgRole.ADMIN,
        )
        async with factory() as s:
            await set_rls_tenant_context(s, wrong_ctx.user_id, wrong_ctx.organization_id)
            with pytest.raises(NotFoundError):
                await load_trusted_source_context(WorkflowRepository(s), wrong_ctx, p1.workflow_id)
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_pg_actual_report_mutation_recovery_no_duplicate() -> None:
    settings = _load_pg_settings()
    env_vals = dotenv_values(".env")
    admin_url = os.getenv("TEST_POSTGRES_URL") or str(env_vals.get("DATABASE_URL"))
    admin_uid = await _resolve_admin_id(admin_url)
    engine = create_engine_from_settings(settings)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        ctx = await _build_runtime_ctx(factory, admin_uid)
        compiled = CompiledIntent(
            intent_type=IntentType.REPORT_GENERATION,
            primary_objective="Generate a revenue report for the previous calendar month.",
            time_preset=RelativeTimePreset.PREVIOUS_CALENDAR_MONTH,
            requested_output=OutputFormat.SUMMARY_REPORT,
            report_type="revenue_summary",
        )
        async with factory() as s:
            await set_rls_tenant_context(s, ctx.user_id, ctx.organization_id)
            norm = await IntentNormalizer(s).normalize(compiled, ctx.organization_id)
            assert norm.intent is not None
            plan, _ = DeterministicWorkflowPlanner().build_plan(norm.intent, ctx)
            assert plan.requires_approval is True
            await WorkflowRepository(s).create_workflow_plan(ctx, plan)
            await s.commit()

        # Approve plan
        async with factory() as s:
            await set_rls_tenant_context(s, ctx.user_id, ctx.organization_id)
            await WorkflowExecutor(s, session_factory=factory, settings=settings).approve_workflow(
                ctx, plan.workflow_id, note="PG closure test"
            )
            await s.commit()

        # Verify 0 reports exist for this workflow before execution
        async with factory() as s:
            await set_rls_tenant_context(s, ctx.user_id, ctx.organization_id)
            pre_count = (
                await s.execute(
                    select(func.count(Report.id)).where(Report.workflow_run_id == plan.workflow_id)
                )
            ).scalar_one()
            assert pre_count == 0

        # Interrupt AFTER generate_report commits, right at compose_workspace
        compose_step = next(st.step_key for st in plan.steps if st.action_id == "compose_workspace")
        async with factory() as s:
            await set_rls_tenant_context(s, ctx.user_id, ctx.organization_id)
            ex = WorkflowExecutor(s, session_factory=factory, settings=settings)
            interrupted = await ex.execute_workflow(
                ctx,
                plan.workflow_id,
                idempotency_key=f"pg-mut-rec-{uuid4().hex[:8]}",
                demo_fault_injection=DemoFaultConfigRequest(
                    step_key=compose_step,
                    scenario="simulated_interruption",
                ),
            )
            assert interrupted.status == "interrupted"
            await s.commit()

        # Exactly 1 report committed before interruption
        async with factory() as s:
            await set_rls_tenant_context(s, ctx.user_id, ctx.organization_id)
            mid_count = (
                await s.execute(
                    select(func.count(Report.id)).where(Report.workflow_run_id == plan.workflow_id)
                )
            ).scalar_one()
            assert mid_count == 1

        # Resume -> must reuse generate_report checkpoint and NOT create a second report
        gen_calls = 0
        orig_gen = ACTION_HANDLERS["generate_report"]

        async def _guarded_gen(actx: ActionExecutionContext):
            nonlocal gen_calls
            gen_calls += 1
            return await orig_gen(actx)

        async with factory() as s:
            await set_rls_tenant_context(s, ctx.user_id, ctx.organization_id)
            ex_res = WorkflowExecutor(
                s,
                session_factory=factory,
                handlers={**ACTION_HANDLERS, "generate_report": _guarded_gen},
                settings=settings,
            )
            resumed = await ex_res.resume_workflow(ctx, plan.workflow_id)
            assert resumed.status == "completed"
            assert gen_calls == 0
            await s.commit()

        async with factory() as s:
            await set_rls_tenant_context(s, ctx.user_id, ctx.organization_id)
            post_count = (
                await s.execute(
                    select(func.count(Report.id)).where(Report.workflow_run_id == plan.workflow_id)
                )
            ).scalar_one()
            assert post_count == 1
    finally:
        await engine.dispose()
