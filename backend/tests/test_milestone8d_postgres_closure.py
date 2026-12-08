from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

import pytest
from app.core.config import Settings
from app.core.exceptions import BadRequestError
from app.core.security import CurrentContext
from app.db.session import create_engine_from_settings
from app.execution.executor import WorkflowExecutor
from app.intelligence.compiler import IntentCompiler
from app.intelligence.normalization import IntentNormalizer
from app.intelligence.provider import IntentProvider, ProviderCompileResult
from app.models.commerce import Customer, Transaction
from app.models.operations import Report, WorkflowRun
from app.models.organization import Organization, OrganizationMembership, Profile
from app.repositories.report_repo import ReportRepository
from app.repositories.workflow_repository import WorkflowRepository
from app.schemas.auth import OrgRole
from app.schemas.intent import CompiledIntent, IntentType
from app.services.intent_service import ClarificationStore, IntentService
from app.services.workspace_service import ReportService
from app.workflows.planner import DeterministicWorkflowPlanner
from app.workflows.registry import DEFAULT_ACTION_REGISTRY
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_PG_TESTS") != "1",
    reason="Opt-in isolated PostgreSQL closure tests require RUN_LIVE_PG_TESTS=1",
)


class _StubReportProvider(IntentProvider):
    async def compile_intent(self, objective: str) -> ProviderCompileResult:
        return ProviderCompileResult(
            intent=CompiledIntent(
                intent_type=IntentType.CLARIFICATION_REQUIRED,
                primary_objective=objective,
                requested_capabilities=[IntentType.CLARIFICATION_REQUIRED],
                clarification_field="report_type",
                report_type=None,
                time_preset=None,
                requested_output="workspace_view",
            ),
            provider_model="stub-gemini-flash-lite",
            latency_ms=5,
        )


def _pg_url() -> str:
    return os.getenv(
        "TEST_POSTGRES_URL",
        "postgresql+asyncpg://postgres:postgres@127.0.0.1:55439/wayfold_test",
    )


async def _seed_org_and_admin(session: AsyncSession) -> CurrentContext:
    org_id = uuid4()
    user_id = uuid4()
    email = f"admin-{user_id.hex[:6]}@pg.test"
    has_auth_users = (await session.execute(text("SELECT to_regclass('auth.users')"))).scalar_one()
    if has_auth_users is not None:
        await session.execute(
            text("INSERT INTO auth.users (id, email) VALUES (:uid, :email) ON CONFLICT DO NOTHING"),
            {"uid": str(user_id), "email": email},
        )
    session.add(
        Organization(id=org_id, name=f"PG Closure {org_id.hex[:6]}", slug=f"pg-{org_id.hex[:8]}")
    )
    session.add(Profile(id=user_id, email=email, full_name="PG Admin"))
    await session.flush()
    session.add(OrganizationMembership(organization_id=org_id, user_id=user_id, role="ADMIN"))
    await session.commit()
    return CurrentContext(
        user_id=user_id,
        email=email,
        full_name="PG Admin",
        organization_id=org_id,
        organization_name="PG Closure",
        organization_slug=f"pg-{org_id.hex[:8]}",
        role=OrgRole.ADMIN,
    )


@pytest.mark.asyncio
async def test_pg_transaction_safety_commit_failure_concurrent_and_replay() -> None:
    """Verify against real PostgreSQL 16:
    1. Commit failure rolls back and preserves clarification token for retry (0 -> 1 workflow_runs).
    2. Concurrent duplicate clarification creates at most 1 persisted workflow_run.
    3. Replay after successful commit is rejected (persisted count remains 1).
    """
    pg_url = _pg_url()
    engine = create_engine_from_settings(
        Settings(
            ENVIRONMENT="development",
            DATABASE_URL=pg_url,
            RUNTIME_DATABASE_URL=pg_url,
            SUPABASE_URL="https://example.supabase.co",
        )
    )
    Session = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with Session() as seed_session:
            ctx = await _seed_org_and_admin(seed_session)

        store = ClarificationStore(max_entries=100, ttl_seconds=300)

        def make_service(session: AsyncSession) -> IntentService:
            return IntentService(
                compiler=IntentCompiler(
                    provider=_StubReportProvider(), normalizer=IntentNormalizer(session)
                ),
                planner=DeterministicWorkflowPlanner(
                    registry=DEFAULT_ACTION_REGISTRY, max_steps=10, max_edges=20
                ),
                repo=WorkflowRepository(session),
                clarification_store=store,
            )

        # 1. Plan -> clarification_required
        async with Session() as s1:
            plan_res = await make_service(s1).plan_objective(ctx, "Generate a report")
            await s1.commit()
        assert plan_res.outcome == "clarification_required"
        assert plan_res.clarification is not None
        token = plan_res.clarification.clarification_token

        # 2. Simulate real DB commit failure during clarify_objective
        async with Session() as s_fail:
            svc_fail = make_service(s_fail)
            with patch.object(
                s_fail, "commit", side_effect=RuntimeError("Simulated PG commit failure")
            ):
                with pytest.raises(RuntimeError, match="Simulated PG commit failure"):
                    await svc_fail.clarify_objective(
                        ctx, clarification_token=token, selected_value="revenue_summary"
                    )
            await s_fail.rollback()

        async with Session() as s_check1:
            cnt1 = (
                await s_check1.execute(
                    select(func.count(WorkflowRun.id)).where(
                        WorkflowRun.organization_id == ctx.organization_id
                    )
                )
            ).scalar_one()
        assert cnt1 == 0

        # 3. Concurrent retry with the preserved token -> only 1 succeeds, 1 persisted row
        async def run_clarify() -> tuple[str, str]:
            async with Session() as s_conc:
                try:
                    res = await make_service(s_conc).clarify_objective(
                        ctx, clarification_token=token, selected_value="revenue_summary"
                    )
                    return ("ok", res.outcome)
                except BadRequestError as exc:
                    await s_conc.rollback()
                    return ("rejected", str(exc))

        # Slow down apply_clarification slightly to guarantee overlap
        orig_apply = IntentCompiler.apply_clarification

        async def slow_apply(self, compiled, missing_field, selected_value, organization_id):
            await asyncio.sleep(0.05)
            return await orig_apply(self, compiled, missing_field, selected_value, organization_id)

        with patch.object(IntentCompiler, "apply_clarification", slow_apply):
            outcomes = await asyncio.gather(run_clarify(), run_clarify())

        statuses = sorted(o[0] for o in outcomes)
        assert statuses == ["ok", "rejected"], outcomes

        async with Session() as s_check2:
            cnt2 = (
                await s_check2.execute(
                    select(func.count(WorkflowRun.id)).where(
                        WorkflowRun.organization_id == ctx.organization_id
                    )
                )
            ).scalar_one()
        assert cnt2 == 1

        # 4. Replay after commit is rejected and count remains 1
        async with Session() as s_replay:
            with pytest.raises(BadRequestError, match="expired or not found"):
                await make_service(s_replay).clarify_objective(
                    ctx, clarification_token=token, selected_value="revenue_summary"
                )
    finally:
        await engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("report_choice", "expected_title_prefix"),
    [
        ("revenue_summary", "Revenue Summary"),
        ("gateway_health", "Gateway Health"),
        ("transaction_ledger", "Transaction Ledger"),
    ],
)
async def test_pg_report_semantic_correctness_end_to_end(
    report_choice: str, expected_title_prefix: str
) -> None:
    """Validate full lifecycle on isolated PostgreSQL for each report option:
    clarify -> plan -> 0 reports before approval -> approve -> execute -> 1 distinct persisted report -> CSV export.
    """
    pg_url = _pg_url()
    engine = create_engine_from_settings(
        Settings(
            ENVIRONMENT="development",
            DATABASE_URL=pg_url,
            RUNTIME_DATABASE_URL=pg_url,
            SUPABASE_URL="https://example.supabase.co",
        )
    )
    Session = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with Session() as seed_session:
            ctx = await _seed_org_and_admin(seed_session)
            cust_id = uuid4()
            seed_session.add(
                Customer(
                    id=cust_id,
                    organization_id=ctx.organization_id,
                    name="Synthetic Corp",
                    email="billing@synthetic.test",
                    status="active",
                )
            )
            await seed_session.flush()
            now = datetime.now(UTC)
            seed_session.add_all(
                [
                    Transaction(
                        id=uuid4(),
                        organization_id=ctx.organization_id,
                        customer_id=cust_id,
                        reference=f"TX-OK-1-{report_choice}",
                        amount_cents=15000,
                        currency="USD",
                        status="succeeded",
                        payment_method="card",
                        payment_gateway="Stripe",
                        occurred_at=now - timedelta(days=3),
                    ),
                    Transaction(
                        id=uuid4(),
                        organization_id=ctx.organization_id,
                        customer_id=cust_id,
                        reference=f"TX-FAIL-1-{report_choice}",
                        amount_cents=5000,
                        currency="USD",
                        status="failed",
                        payment_method="card",
                        payment_gateway="PayPulse",
                        failure_code="gateway_timeout",
                        failure_reason="Upstream timeout",
                        occurred_at=now - timedelta(days=2),
                    ),
                ]
            )
            await seed_session.commit()

        store = ClarificationStore(max_entries=100, ttl_seconds=300)
        async with Session() as s:
            svc = IntentService(
                compiler=IntentCompiler(
                    provider=_StubReportProvider(), normalizer=IntentNormalizer(s)
                ),
                planner=DeterministicWorkflowPlanner(
                    registry=DEFAULT_ACTION_REGISTRY, max_steps=10, max_edges=20
                ),
                repo=WorkflowRepository(s),
                clarification_store=store,
            )
            plan_res = await svc.plan_objective(ctx, "Generate a report")
            await s.commit()
            assert plan_res.clarification is not None
            clar_res = await svc.clarify_objective(
                ctx,
                clarification_token=plan_res.clarification.clarification_token,
                selected_value=report_choice,
            )

        assert clar_res.outcome == "planned"
        assert clar_res.plan is not None
        assert clar_res.plan.requires_approval is True
        gen_step = next(st for st in clar_res.plan.steps if st.action_id == "generate_report")
        assert gen_step.parameters["report_type"] == report_choice
        workflow_id = clar_res.plan.workflow_id

        # No report persisted before approval
        async with Session() as s_pre:
            pre_count = (
                await s_pre.execute(
                    select(func.count(Report.id)).where(
                        Report.organization_id == ctx.organization_id
                    )
                )
            ).scalar_one()
        assert pre_count == 0

        # Approve & execute
        async with Session() as s_exec:
            executor = WorkflowExecutor(session=s_exec, session_factory=Session)
            await executor.approve_workflow(ctx, workflow_id)
            await s_exec.commit()

            exec_res = await executor.execute_workflow(ctx, workflow_id)
            await s_exec.commit()

            assert exec_res.status == "completed"
            ws = await executor.get_adaptive_workspace(ctx, workflow_id)
            assert ws.workspace is not None
            assert ws.workspace["layout_variant"] == "report"

        # Exactly 1 persisted report with distinct title and report-specific payload
        async with Session() as s_post:
            reports = list(
                (
                    await s_post.execute(
                        select(Report).where(Report.organization_id == ctx.organization_id)
                    )
                )
                .scalars()
                .all()
            )
            assert len(reports) == 1
            rep = reports[0]
            assert rep.report_type == report_choice
            assert rep.title.startswith(expected_title_prefix)
            summary = rep.summary_json or {}
            assert summary.get("net_revenue_cents") == 15000
            assert summary.get("total_transactions") == 2
            if report_choice == "gateway_health":
                assert summary.get("report_focus") == "gateway_health"
                assert len(summary.get("gateway_health", [])) == 2
            elif report_choice == "transaction_ledger":
                assert summary.get("report_focus") == "transaction_ledger"
                assert summary.get("ledger_entry_count") == 2
                assert len(summary.get("ledger_entries", [])) == 2

            # Verify CSV export content matches synthetic transactions
            csv_text = await ReportService(ReportRepository(s_post)).export_csv(
                ctx.organization_id, start_date=rep.period_start, end_date=rep.period_end
            )
            assert f"TX-OK-1-{report_choice}" in csv_text
            assert f"TX-FAIL-1-{report_choice}" in csv_text
    finally:
        await engine.dispose()
