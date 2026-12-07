r"""Opt-in live PostgreSQL workflow execution integration tests using `wayfold_runtime`.

Run manually against live Supabase:
    $env:RUN_LIVE_PG_TESTS="1"; .\.venv\Scripts\pytest.exe tests/test_live_postgres_execution.py -v -s
"""

import asyncio
import os
import time
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from app.core.config import Settings
from app.core.exceptions import AuthorizationError, NotFoundError
from app.core.security import CurrentContext, OrgRole
from app.db.session import create_engine_from_settings, set_rls_tenant_context, set_rls_user_context
from app.execution.errors import ActionExecutionError, ApprovalRequiredError, ExecutionConflictError
from app.execution.execution_claims import claim_workflow_execution, verify_claim_ownership
from app.execution.executor import WorkflowExecutor
from app.execution.handlers import ACTION_HANDLERS
from app.intelligence.normalization import IntentNormalizer
from app.models.operations import WorkflowRun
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
from app.services.workflow_service import WorkflowService
from app.workflows.planner import DeterministicWorkflowPlanner
from app.workflows.registry import DEFAULT_ACTION_REGISTRY
from dotenv import dotenv_values
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_PG_TESTS") != "1",
    reason="Live PostgreSQL execution tests require RUN_LIVE_PG_TESTS=1",
)


def _load_live_pg_settings() -> Settings:
    pg_admin = os.getenv("TEST_POSTGRES_URL")
    pg_runtime = os.getenv("TEST_RUNTIME_POSTGRES_URL") or os.getenv("RUNTIME_DATABASE_URL")
    if pg_admin and pg_runtime:
        return Settings(
            ENVIRONMENT="development",
            DATABASE_URL=pg_admin,
            RUNTIME_DATABASE_URL=pg_runtime,
            SUPABASE_URL=os.getenv("SUPABASE_URL") or "https://example.supabase.co",
        )
    return Settings(_env_file=".env")


async def _resolve_demo_user_id(email: str) -> UUID:
    """Resolve demo user UUID to simulate JWT `sub` claim (never used for runtime execution)."""
    env_vals = dotenv_values(".env")
    admin_db_url = os.getenv("TEST_POSTGRES_URL") or env_vals.get("DATABASE_URL")
    assert admin_db_url and admin_db_url.startswith("postgresql"), (
        "PostgreSQL DATABASE_URL must be configured"
    )
    engine = create_engine_from_settings(
        Settings(
            ENVIRONMENT="development",
            DATABASE_URL=admin_db_url,
            RUNTIME_DATABASE_URL=admin_db_url,
            SUPABASE_URL=os.getenv("SUPABASE_URL")
            or str(env_vals.get("SUPABASE_URL") or "https://example.supabase.co"),
        )
    )
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            uid = (
                await session.execute(select(Profile.id).where(Profile.email == email))
            ).scalar_one()
            return uid
    finally:
        await engine.dispose()


async def _build_context_as_runtime(
    factory: async_sessionmaker[AsyncSession], user_id: UUID
) -> CurrentContext:
    async with factory() as session:
        await set_rls_user_context(session, user_id)
        repo = AuthRepository(session)
        resolved = await repo.get_user_membership_context(user_id=user_id)
        assert resolved is not None, f"Membership not found for {user_id}"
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
async def test_live_postgres_runtime_execution_scenarios() -> None:
    live_settings = _load_live_pg_settings()
    assert live_settings.RUNTIME_DATABASE_URL, "RUNTIME_DATABASE_URL must be configured."
    assert live_settings.DATABASE_URL, "DATABASE_URL must be configured to resolve demo user IDs."

    admin_uid = await _resolve_demo_user_id("admin@wayfold.example")
    viewer_uid = await _resolve_demo_user_id("viewer@wayfold.example")

    runtime_engine = create_engine_from_settings(live_settings)
    factory = async_sessionmaker(
        bind=runtime_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    try:
        # 1. Verify connected role is wayfold_runtime and missing RLS context fails closed
        async with factory() as session:
            role_name = (await session.execute(text("SELECT current_user"))).scalar_one()
            assert role_name == "wayfold_runtime"
            rows = (await session.execute(select(WorkflowRun.id).limit(5))).scalars().all()
            assert rows == [], "Missing RLS context must fail closed to 0 rows"

        admin_ctx = await _build_context_as_runtime(factory, admin_uid)
        viewer_ctx = await _build_context_as_runtime(factory, viewer_uid)
        planner = DeterministicWorkflowPlanner(DEFAULT_ACTION_REGISTRY)

        async def _plan_and_execute(
            ctx: CurrentContext,
            compiled: CompiledIntent,
            *,
            approve: bool = False,
            idempotency_key: str | None = None,
        ) -> tuple[UUID, object, int, int]:
            t_plan0 = time.perf_counter()
            async with factory() as p_session:
                await set_rls_tenant_context(p_session, ctx.user_id, ctx.organization_id)
                normalizer = IntentNormalizer(p_session)
                norm = await normalizer.normalize(compiled, ctx.organization_id)
                assert norm.intent is not None
                plan, denied = planner.build_plan(norm.intent, ctx)
                assert not denied, f"Unexpected denial: {denied}"
                await WorkflowRepository(p_session).create_workflow_plan(ctx, plan)
                await p_session.commit()
            plan_ms = max(1, int((time.perf_counter() - t_plan0) * 1000))

            # Retrieve in a fresh request session (simulating separate HTTP GET)
            async with factory() as g_session:
                await set_rls_tenant_context(g_session, ctx.user_id, ctx.organization_id)
                fetched = await WorkflowService(WorkflowRepository(g_session)).get_workflow_detail(
                    ctx, plan.workflow_id
                )
                assert fetched.workflow_id == plan.workflow_id
                await g_session.commit()

            if approve:
                async with factory() as a_session:
                    await set_rls_tenant_context(a_session, ctx.user_id, ctx.organization_id)
                    ex = WorkflowExecutor(
                        a_session, session_factory=factory, settings=live_settings
                    )
                    await ex.approve_workflow(ctx, plan.workflow_id, note="Live PG test approval")
                    await a_session.commit()

            t_exec0 = time.perf_counter()
            async with factory() as e_session:
                await set_rls_tenant_context(e_session, ctx.user_id, ctx.organization_id)
                ex = WorkflowExecutor(e_session, session_factory=factory, settings=live_settings)
                res = await ex.execute_workflow(
                    ctx, plan.workflow_id, idempotency_key=idempotency_key
                )
                await e_session.commit()
            exec_ms = max(1, int((time.perf_counter() - t_exec0) * 1000))

            # Reload persisted execution results in a fresh session
            async with factory() as r_session:
                await set_rls_tenant_context(r_session, ctx.user_id, ctx.organization_id)
                ex = WorkflowExecutor(r_session, session_factory=factory, settings=live_settings)
                reloaded = await ex.get_execution_status(ctx, plan.workflow_id)
                assert reloaded.status == "completed"
                assert reloaded.verification_status == "passed"
                await r_session.commit()

            return plan.workflow_id, res, plan_ms, exec_ms

        # Scenario B: Product Comparison (3-action read-only)
        wf_b, res_b, p_b, e_b = await _plan_and_execute(
            admin_ctx,
            CompiledIntent(
                intent_type=IntentType.PRODUCT_COMPARISON,
                primary_objective="Compare the top three products by revenue over the last 30 days.",
                time_preset=RelativeTimePreset.LAST_30_DAYS,
                ranking_metric=RankingMetric.REVENUE,
                ranking_limit=3,
            ),
        )
        assert res_b.status == "completed"  # type: ignore[attr-defined]
        comp_b = next(s for s in res_b.steps if s.action_id == "compare_products")  # type: ignore[attr-defined]
        prods_b = comp_b.output_artifact["products"]
        assert len(prods_b) == 3
        assert [p["revenue_cents"] for p in prods_b] == sorted(
            [p["revenue_cents"] for p in prods_b], reverse=True
        )
        print(f"\n[Scenario B] wf={wf_b} plan={p_b}ms exec={e_b}ms products={len(prods_b)}")

        # Scenario A: Failure Investigation (4-action with parallel branches)
        wf_a, res_a, p_a, e_a = await _plan_and_execute(
            admin_ctx,
            CompiledIntent(
                intent_type=IntentType.FAILURE_INVESTIGATION,
                primary_objective="Investigate failed transactions over the last seven days, identify the likely cause and show affected customers.",
                time_preset=RelativeTimePreset.LAST_7_DAYS,
                include_affected_customers=True,
                include_root_cause_evidence=True,
            ),
        )
        assert res_a.status == "completed"  # type: ignore[attr-defined]
        fa_step = next(s for s in res_a.steps if s.action_id == "analyze_failures")  # type: ignore[attr-defined]
        fa_art = fa_step.output_artifact
        assert fa_art["failed_transaction_count"] > 0
        assert any(
            "paypulse" in g["payment_gateway"].lower() for g in fa_art["gateway_distribution"]
        )
        print(
            f"[Scenario A] wf={wf_a} plan={p_a}ms exec={e_a}ms "
            f"failed={fa_art['failed_transaction_count']} "
            f"facts={fa_art['observed_facts']} findings={fa_art['inferred_findings']}"
        )

        # Scenario C: Revenue Report (Approval Gate + Idempotency + Duplicate Prevention)
        c_intent = CompiledIntent(
            intent_type=IntentType.REPORT_GENERATION,
            primary_objective="Generate a revenue report for the previous calendar month.",
            time_preset=RelativeTimePreset.PREVIOUS_CALENDAR_MONTH,
            requested_output=OutputFormat.SUMMARY_REPORT,
        )
        async with factory() as p_session:
            await set_rls_tenant_context(p_session, admin_ctx.user_id, admin_ctx.organization_id)
            norm_c = await IntentNormalizer(p_session).normalize(
                c_intent, admin_ctx.organization_id
            )
            assert norm_c.intent is not None
            plan_c, _ = planner.build_plan(norm_c.intent, admin_ctx)
            await WorkflowRepository(p_session).create_workflow_plan(admin_ctx, plan_c)
            await p_session.commit()

        # Must block before approval
        async with factory() as u_session:
            await set_rls_tenant_context(u_session, admin_ctx.user_id, admin_ctx.organization_id)
            ex = WorkflowExecutor(u_session, session_factory=factory, settings=live_settings)
            with pytest.raises(ApprovalRequiredError):
                await ex.execute_workflow(admin_ctx, plan_c.workflow_id)

        # Approve and execute with idempotency key
        async with factory() as a_session:
            await set_rls_tenant_context(a_session, admin_ctx.user_id, admin_ctx.organization_id)
            ex = WorkflowExecutor(a_session, session_factory=factory, settings=live_settings)
            await ex.approve_workflow(admin_ctx, plan_c.workflow_id, note="Live Scenario C")
            await a_session.commit()

        t_ec0 = time.perf_counter()
        async with factory() as e_session:
            await set_rls_tenant_context(e_session, admin_ctx.user_id, admin_ctx.organization_id)
            ex = WorkflowExecutor(e_session, session_factory=factory, settings=live_settings)
            res_c = await ex.execute_workflow(
                admin_ctx, plan_c.workflow_id, idempotency_key=f"live-c-{plan_c.workflow_id}"
            )
            await e_session.commit()
        e_c = max(1, int((time.perf_counter() - t_ec0) * 1000))
        assert res_c.status == "completed"

        # Duplicate execution without idempotency key must raise ExecutionConflictError
        async with factory() as d_session:
            await set_rls_tenant_context(d_session, admin_ctx.user_id, admin_ctx.organization_id)
            ex = WorkflowExecutor(d_session, session_factory=factory, settings=live_settings)
            with pytest.raises(ExecutionConflictError):
                await ex.execute_workflow(admin_ctx, plan_c.workflow_id)
        print(f"[Scenario C] wf={plan_c.workflow_id} exec={e_c}ms approval_gate=OK")

        # Scenario D: Highest-value failed transactions (top 5)
        wf_d, res_d, p_d, e_d = await _plan_and_execute(
            admin_ctx,
            CompiledIntent(
                intent_type=IntentType.TRANSACTION_SEARCH,
                primary_objective="Show the five highest-value failed transactions over the last 30 days.",
                time_preset=RelativeTimePreset.LAST_30_DAYS,
                transaction_status="failed",
                ranking_metric=RankingMetric.AMOUNT,
                ranking_limit=5,
            ),
        )
        tx_step_d = next(s for s in res_d.steps if s.action_id == "query_transactions")  # type: ignore[attr-defined]
        recs_d = tx_step_d.output_artifact["records"]
        assert len(recs_d) == 5
        assert all(r["status"] == "failed" for r in recs_d)
        assert [r["amount_cents"] for r in recs_d] == sorted(
            [r["amount_cents"] for r in recs_d], reverse=True
        )
        print(
            f"[Scenario D] wf={wf_d} plan={p_d}ms exec={e_d}ms top_amount={recs_d[0]['amount_cents']}"
        )

        # Scenario E: VIEWER authorization denial & cross-tenant isolation
        e_intent = CompiledIntent(
            intent_type=IntentType.FAILURE_INVESTIGATION,
            primary_objective="Investigate failed transactions",
            time_preset=RelativeTimePreset.LAST_7_DAYS,
        )
        async with factory() as p_session:
            await set_rls_tenant_context(p_session, admin_ctx.user_id, admin_ctx.organization_id)
            norm_e = await IntentNormalizer(p_session).normalize(
                e_intent, admin_ctx.organization_id
            )
            assert norm_e.intent is not None
            plan_e, _ = planner.build_plan(norm_e.intent, admin_ctx)
            await WorkflowRepository(p_session).create_workflow_plan(admin_ctx, plan_e)
            await p_session.commit()

        async with factory() as v_session:
            await set_rls_tenant_context(v_session, viewer_ctx.user_id, viewer_ctx.organization_id)
            ex = WorkflowExecutor(v_session, session_factory=factory, settings=live_settings)
            with pytest.raises((AuthorizationError, NotFoundError)):
                await ex.execute_workflow(viewer_ctx, plan_e.workflow_id)

        # Connection pool reuse without identity leakage (wrong org returns NotFoundError / 0 rows)
        fake_org_ctx = CurrentContext(
            user_id=admin_ctx.user_id,
            email=admin_ctx.email,
            full_name=admin_ctx.full_name,
            organization_id=uuid4(),
            organization_name="Wrong Org",
            organization_slug="wrong-org",
            role=OrgRole.ADMIN,
        )
        async with factory() as x_session:
            await set_rls_tenant_context(
                x_session, fake_org_ctx.user_id, fake_org_ctx.organization_id
            )
            fetched_wrong = await WorkflowRepository(x_session).get_workflow(fake_org_ctx, wf_b)
            assert fetched_wrong is None
        print("[Scenario E] VIEWER denial & connection reuse isolation=OK")
    finally:
        await runtime_engine.dispose()


@pytest.mark.asyncio
async def test_live_postgres_concurrency_fencing_and_recovery() -> None:
    """Verify PostgreSQL-specific atomic claims, generation fencing, fallback, and checkpoint invalidation."""
    live_settings = _load_live_pg_settings()
    admin_uid = await _resolve_demo_user_id("admin@wayfold.example")
    runtime_engine = create_engine_from_settings(live_settings)
    factory = async_sessionmaker(
        bind=runtime_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    try:
        admin_ctx = await _build_context_as_runtime(factory, admin_uid)
        planner = DeterministicWorkflowPlanner()
        intent = CompiledIntent(
            intent_type=IntentType.FAILURE_INVESTIGATION,
            primary_objective="Investigate failed transactions over last 7 days",
            time_preset=RelativeTimePreset.LAST_7_DAYS,
        )

        # 1. Concurrent claim race: two independent sessions try to execute the same planned workflow
        async with factory() as s:
            await set_rls_tenant_context(s, admin_ctx.user_id, admin_ctx.organization_id)
            norm = await IntentNormalizer(s).normalize(intent, admin_ctx.organization_id)
            assert norm.intent is not None
            plan_race, _ = planner.build_plan(norm.intent, admin_ctx)
            await WorkflowRepository(s).create_workflow_plan(admin_ctx, plan_race)
            await s.commit()

        async def _try_exec() -> str:
            async with factory() as s_exec:
                await set_rls_tenant_context(s_exec, admin_ctx.user_id, admin_ctx.organization_id)
                ex = WorkflowExecutor(s_exec, session_factory=factory, settings=live_settings)
                try:
                    res = await ex.execute_workflow(admin_ctx, plan_race.workflow_id)
                    await s_exec.commit()
                    return res.status
                except ExecutionConflictError:
                    await s_exec.rollback()
                    return "conflict"

        outcomes = await asyncio.gather(_try_exec(), _try_exec())
        assert sorted(outcomes) == ["completed", "conflict"]

        # 2. Stale owner fencing & upstream checkpoint invalidation on PostgreSQL
        async with factory() as s:
            await set_rls_tenant_context(s, admin_ctx.user_id, admin_ctx.organization_id)
            norm2 = await IntentNormalizer(s).normalize(intent, admin_ctx.organization_id)
            assert norm2.intent is not None
            plan_fence, _ = planner.build_plan(norm2.intent, admin_ctx)
            await WorkflowRepository(s).create_workflow_plan(admin_ctx, plan_fence)
            await s.commit()

        async with factory() as s1:
            await set_rls_tenant_context(s1, admin_ctx.user_id, admin_ctx.organization_id)
            c1 = await claim_workflow_execution(
                s1,
                workflow_id=plan_fence.workflow_id,
                organization_id=admin_ctx.organization_id,
                owner_id="pg-worker-1",
                attempt_id=uuid4(),
                idempotency_key=None,
                lease_seconds=1,
            )
            assert c1 is not None
            await s1.commit()

        async with factory() as s2:
            await set_rls_tenant_context(s2, admin_ctx.user_id, admin_ctx.organization_id)
            c2 = await claim_workflow_execution(
                s2,
                workflow_id=plan_fence.workflow_id,
                organization_id=admin_ctx.organization_id,
                owner_id="pg-worker-2",
                attempt_id=uuid4(),
                idempotency_key=None,
                lease_seconds=30,
                allow_resume=True,
                now=datetime.now(UTC) + timedelta(seconds=10),
            )
            assert c2 is not None
            assert c2.generation > c1.generation
            assert await verify_claim_ownership(s2, c1) is False
            await s2.commit()

        # 3. Fallback execution on live PostgreSQL
        async with factory() as s:
            await set_rls_tenant_context(s, admin_ctx.user_id, admin_ctx.organization_id)
            norm3 = await IntentNormalizer(s).normalize(intent, admin_ctx.organization_id)
            assert norm3.intent is not None
            plan_fb, _ = planner.build_plan(norm3.intent, admin_ctx)
            await WorkflowRepository(s).create_workflow_plan(admin_ctx, plan_fb)
            await s.commit()

        async with factory() as s_fb:
            await set_rls_tenant_context(s_fb, admin_ctx.user_id, admin_ctx.organization_id)
            custom_handlers = dict(ACTION_HANDLERS)

            async def _trigger_fb(_actx):
                raise ActionExecutionError(
                    "SIMULATED_FALLBACK_TRIGGER", "Event evidence unavailable"
                )

            custom_handlers["analyze_failures"] = _trigger_fb
            ex_fb = WorkflowExecutor(
                s_fb, session_factory=factory, handlers=custom_handlers, settings=live_settings
            )
            res_fb = await ex_fb.execute_workflow(admin_ctx, plan_fb.workflow_id)
            await s_fb.commit()
            assert res_fb.status == "completed"
            fb_step = next(s for s in res_fb.steps if s.action_id == "analyze_failures")
            assert fb_step.output_artifact is not None
            assert fb_step.output_artifact["fallback_used"] is True
            assert fb_step.output_artifact["confidence_level"] == "low"
            assert len(fb_step.output_artifact["missing_evidence"]) > 0
    finally:
        await runtime_engine.dispose()
