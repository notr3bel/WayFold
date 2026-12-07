import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from app.api.v1.endpoints.intents import get_intent_provider
from app.execution.context import ActionExecutionContext
from app.execution.errors import ActionExecutionError
from app.execution.executor import WorkflowExecutor
from app.execution.handlers import ACTION_HANDLERS
from app.intelligence.provider import ProviderCompileResult
from app.models.commerce import (
    Customer,
    Product,
    Transaction,
    TransactionEvent,
    TransactionItem,
)
from app.models.operations import AuditLog, Report, WorkflowRun
from app.models.organization import Organization, OrganizationMembership, Profile
from app.schemas.intent import (
    CompiledIntent,
    IntentType,
    OutputFormat,
    RankingMetric,
    RelativeTimePreset,
)
from app.workflows.definitions import ALL_ROLES, ActionDefinition
from app.workflows.registry import DEFAULT_ACTION_REGISTRY, ActionRegistry
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from tests.conftest import make_jwt
from tests.test_milestone2_planning import FakeIntentProvider


async def _seed_execution_data(db_session: AsyncSession) -> dict[str, object]:
    now = datetime.now(UTC)
    org_a = Organization(id=uuid4(), name="Meridian Exec", slug="meridian-exec")
    org_b = Organization(id=uuid4(), name="Other Tenant", slug="other-tenant")
    admin_id = uuid4()
    viewer_id = uuid4()
    other_admin_id = uuid4()

    db_session.add_all(
        [
            org_a,
            org_b,
            Profile(id=admin_id, email="exec-admin@wayfold.test", full_name="Exec Admin"),
            Profile(id=viewer_id, email="exec-viewer@wayfold.test", full_name="Exec Viewer"),
            Profile(id=other_admin_id, email="other@wayfold.test", full_name="Other Admin"),
            OrganizationMembership(organization_id=org_a.id, user_id=admin_id, role="ADMIN"),
            OrganizationMembership(organization_id=org_a.id, user_id=viewer_id, role="VIEWER"),
            OrganizationMembership(organization_id=org_b.id, user_id=other_admin_id, role="ADMIN"),
        ]
    )

    cust1 = Customer(
        id=uuid4(),
        organization_id=org_a.id,
        name="Acme Retail",
        email="billing@acme.test",
        company="Acme Corp",
        segment="enterprise",
        country="US",
        status="active",
    )
    cust2 = Customer(
        id=uuid4(),
        organization_id=org_a.id,
        name="Beacon Labs",
        email="ops@beacon.test",
        company="Beacon Inc",
        segment="mid_market",
        country="US",
        status="active",
    )
    db_session.add_all([cust1, cust2])

    p1 = Product(
        id=uuid4(),
        organization_id=org_a.id,
        sku="SKU-PRO",
        name="Wayfold Enterprise Suite",
        category="software",
        unit_price_cents=50_000,
        currency="USD",
        is_active=True,
    )
    p2 = Product(
        id=uuid4(),
        organization_id=org_a.id,
        sku="SKU-API",
        name="Gateway Telemetry Add-on",
        category="addon",
        unit_price_cents=20_000,
        currency="USD",
        is_active=True,
    )
    p3 = Product(
        id=uuid4(),
        organization_id=org_a.id,
        sku="SKU-CORE",
        name="Core Checkout SDK",
        category="software",
        unit_price_cents=10_000,
        currency="USD",
        is_active=True,
    )
    db_session.add_all([p1, p2, p3])

    # Succeeded transactions (for product ranking & revenue)
    s_tx1 = Transaction(
        id=uuid4(),
        organization_id=org_a.id,
        customer_id=cust1.id,
        reference="TX-SUCC-1",
        status="succeeded",
        amount_cents=100_000,
        currency="USD",
        payment_method="card",
        payment_gateway="StripeCore",
        occurred_at=now - timedelta(days=2),
    )
    s_tx2 = Transaction(
        id=uuid4(),
        organization_id=org_a.id,
        customer_id=cust2.id,
        reference="TX-SUCC-2",
        status="succeeded",
        amount_cents=40_000,
        currency="USD",
        payment_method="card",
        payment_gateway="StripeCore",
        occurred_at=now - timedelta(days=3),
    )
    s_tx3 = Transaction(
        id=uuid4(),
        organization_id=org_a.id,
        customer_id=cust2.id,
        reference="TX-SUCC-3",
        status="succeeded",
        amount_cents=10_000,
        currency="USD",
        payment_method="ach",
        payment_gateway="AdyenDirect",
        occurred_at=now - timedelta(days=4),
    )
    db_session.add_all([s_tx1, s_tx2, s_tx3])
    db_session.add_all(
        [
            TransactionItem(
                organization_id=org_a.id,
                transaction_id=s_tx1.id,
                product_id=p1.id,
                quantity=2,
                unit_price_cents=50_000,
                total_cents=100_000,
            ),
            TransactionItem(
                organization_id=org_a.id,
                transaction_id=s_tx2.id,
                product_id=p2.id,
                quantity=2,
                unit_price_cents=20_000,
                total_cents=40_000,
            ),
            TransactionItem(
                organization_id=org_a.id,
                transaction_id=s_tx3.id,
                product_id=p3.id,
                quantity=1,
                unit_price_cents=10_000,
                total_cents=10_000,
            ),
        ]
    )

    # Seeded PayPulse Gateway failure incident (6 failed transactions + timeout events)
    for idx in range(6):
        c = cust1 if idx % 2 == 0 else cust2
        ftx = Transaction(
            id=uuid4(),
            organization_id=org_a.id,
            customer_id=c.id,
            reference=f"TX-FAIL-{idx}",
            status="failed",
            amount_cents=25_000 + idx * 5_000,
            currency="USD",
            payment_method="card",
            payment_gateway="PayPulse",
            failure_code="GATEWAY_TIMEOUT",
            failure_reason="Upstream PayPulse settlement timeout",
            occurred_at=now - timedelta(days=1, hours=idx),
        )
        db_session.add(ftx)
        db_session.add(
            TransactionEvent(
                organization_id=org_a.id,
                transaction_id=ftx.id,
                event_type="gateway_timeout",
                status="504",
                gateway="PayPulse",
                latency_ms=8000,
                message="PayPulse upstream socket timeout after 8000ms",
                occurred_at=now - timedelta(days=1, hours=idx),
            )
        )

    await db_session.commit()
    return {
        "org_a": org_a,
        "org_b": org_b,
        "admin_id": admin_id,
        "viewer_id": viewer_id,
        "other_admin_id": other_admin_id,
    }


def _set_fake_compile(client: AsyncClient, compiled: CompiledIntent) -> None:
    provider = FakeIntentProvider(
        ProviderCompileResult(intent=compiled, provider_model="fake-gemini", latency_ms=10)
    )
    client._transport.app.dependency_overrides[get_intent_provider] = lambda: provider  # type: ignore[union-attr]


@pytest.mark.asyncio
async def test_scenario_a_failure_investigation_execution(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    seed = await _seed_execution_data(db_session)
    headers = {"Authorization": f"Bearer {make_jwt(seed['admin_id'])}"}  # type: ignore[arg-type]
    _set_fake_compile(
        client,
        CompiledIntent(
            intent_type=IntentType.FAILURE_INVESTIGATION,
            primary_objective="Investigate failed transactions over the last 7 days",
            time_preset=RelativeTimePreset.LAST_7_DAYS,
            include_affected_customers=True,
            include_root_cause_evidence=True,
        ),
    )

    plan_resp = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Investigate failed transactions over the last 7 days"},
        headers=headers,
    )
    assert plan_resp.status_code == 200
    wf_id = plan_resp.json()["plan"]["workflow_id"]

    exec_resp = await client.post(f"/api/v1/workflows/{wf_id}/execute", headers=headers)
    assert exec_resp.status_code == 200
    body = exec_resp.json()
    assert body["status"] == "completed"
    assert body["verification_status"] == "passed"
    assert body["execution_duration_ms"] >= 1
    assert all(s["status"] == "succeeded" for s in body["steps"])
    assert all(s["verification_status"] == "passed" for s in body["steps"])

    # Verify PayPulse incident discovery from real DB queries
    failure_step = next(s for s in body["steps"] if s["action_id"] == "analyze_failures")
    fa = failure_step["output_artifact"]
    assert fa["failed_transaction_count"] == 6
    assert fa["affected_customer_count"] == 2
    assert any("PayPulse" in f for f in fa["inferred_findings"])
    assert len(fa["supporting_events"]) > 0

    cust_step = next(s for s in body["steps"] if s["action_id"] == "get_affected_customers")
    assert cust_step["output_artifact"]["total_affected_customers"] == 2
    assert body["workspace_contract"]["artifact_type"] == "workspace_layout"

    # Verify GET /results matches persisted execution
    res_resp = await client.get(f"/api/v1/workflows/{wf_id}/results", headers=headers)
    assert res_resp.status_code == 200
    assert res_resp.json()["status"] == "completed"


@pytest.mark.asyncio
async def test_scenario_b_product_comparison_execution(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    seed = await _seed_execution_data(db_session)
    headers = {"Authorization": f"Bearer {make_jwt(seed['admin_id'])}"}  # type: ignore[arg-type]
    _set_fake_compile(
        client,
        CompiledIntent(
            intent_type=IntentType.PRODUCT_COMPARISON,
            primary_objective="Compare the top 3 products by revenue over the last 30 days",
            time_preset=RelativeTimePreset.LAST_30_DAYS,
            ranking_metric=RankingMetric.REVENUE,
            ranking_limit=3,
        ),
    )

    plan_resp = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Compare the top 3 products by revenue over the last 30 days"},
        headers=headers,
    )
    wf_id = plan_resp.json()["plan"]["workflow_id"]

    exec_resp = await client.post(f"/api/v1/workflows/{wf_id}/execute", headers=headers)
    assert exec_resp.status_code == 200
    body = exec_resp.json()
    assert body["status"] == "completed"

    comp_step = next(s for s in body["steps"] if s["action_id"] == "compare_products")
    products = comp_step["output_artifact"]["products"]
    assert len(products) == 3
    assert [p["sku"] for p in products] == ["SKU-PRO", "SKU-API", "SKU-CORE"]
    assert products[0]["revenue_cents"] == 100_000
    assert products[1]["revenue_cents"] == 40_000
    assert products[2]["revenue_cents"] == 10_000


@pytest.mark.asyncio
async def test_scenario_c_report_approval_gate_and_idempotency(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    seed = await _seed_execution_data(db_session)
    headers = {"Authorization": f"Bearer {make_jwt(seed['admin_id'])}"}  # type: ignore[arg-type]
    _set_fake_compile(
        client,
        CompiledIntent(
            intent_type=IntentType.REPORT_GENERATION,
            primary_objective="Generate a revenue report for the previous month",
            time_preset=RelativeTimePreset.PREVIOUS_CALENDAR_MONTH,
            requested_output=OutputFormat.SUMMARY_REPORT,
        ),
    )

    plan_resp = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Generate a revenue report for the previous month"},
        headers=headers,
    )
    assert plan_resp.status_code == 200
    plan = plan_resp.json()["plan"]
    assert plan["requires_approval"] is True
    wf_id = plan["workflow_id"]

    # Executing without approval returns 409 APPROVAL_REQUIRED and moves status to awaiting_approval
    unapproved = await client.post(f"/api/v1/workflows/{wf_id}/execute", headers=headers)
    assert unapproved.status_code == 409
    assert unapproved.json()["error"]["code"] == "APPROVAL_REQUIRED"

    # Approve workflow
    approve_resp = await client.post(
        f"/api/v1/workflows/{wf_id}/approve",
        json={"note": "Approved for monthly close"},
        headers=headers,
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["approval_status"] == "approved"

    # Execute approved workflow
    exec_resp = await client.post(
        f"/api/v1/workflows/{wf_id}/execute",
        json={"idempotency_key": "monthly-report-1"},
        headers=headers,
    )
    assert exec_resp.status_code == 200
    body = exec_resp.json()
    assert body["status"] == "completed"
    report_step = next(s for s in body["steps"] if s["action_id"] == "generate_report")
    assert report_step["output_artifact"]["created_new"] is True
    assert report_step["verification_status"] == "passed"

    # Approval replay must be rejected
    replay_approve = await client.post(f"/api/v1/workflows/{wf_id}/approve", headers=headers)
    assert replay_approve.status_code == 409

    # Idempotent retry returns completed response without creating a second report
    retry_resp = await client.post(
        f"/api/v1/workflows/{wf_id}/execute",
        json={"idempotency_key": "monthly-report-1"},
        headers=headers,
    )
    assert retry_resp.status_code == 200
    report_count = int((await db_session.execute(select(func.count(Report.id)))).scalar_one() or 0)
    assert report_count == 1


@pytest.mark.asyncio
async def test_scenario_d_transaction_search_top_five_failed(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    seed = await _seed_execution_data(db_session)
    headers = {"Authorization": f"Bearer {make_jwt(seed['admin_id'])}"}  # type: ignore[arg-type]
    _set_fake_compile(
        client,
        CompiledIntent(
            intent_type=IntentType.TRANSACTION_SEARCH,
            primary_objective="Show the 5 highest-value failed transactions over the last 30 days",
            time_preset=RelativeTimePreset.LAST_30_DAYS,
            transaction_status="failed",
            ranking_metric=RankingMetric.AMOUNT,
            ranking_limit=5,
        ),
    )

    plan_resp = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Show the 5 highest-value failed transactions over the last 30 days"},
        headers=headers,
    )
    wf_id = plan_resp.json()["plan"]["workflow_id"]

    exec_resp = await client.post(f"/api/v1/workflows/{wf_id}/execute", headers=headers)
    assert exec_resp.status_code == 200
    body = exec_resp.json()
    assert body["status"] == "completed"
    tx_step = next(s for s in body["steps"] if s["action_id"] == "query_transactions")
    records = tx_step["output_artifact"]["records"]
    assert len(records) == 5
    amounts = [r["amount_cents"] for r in records]
    assert amounts == sorted(amounts, reverse=True)
    assert all(r["status"] == "failed" for r in records)


@pytest.mark.asyncio
async def test_scenario_e_authorization_denial_and_cross_tenant_isolation(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    seed = await _seed_execution_data(db_session)
    admin_headers = {"Authorization": f"Bearer {make_jwt(seed['admin_id'])}"}  # type: ignore[arg-type]
    viewer_headers = {"Authorization": f"Bearer {make_jwt(seed['viewer_id'])}"}  # type: ignore[arg-type]
    other_headers = {"Authorization": f"Bearer {make_jwt(seed['other_admin_id'])}"}  # type: ignore[arg-type]

    _set_fake_compile(
        client,
        CompiledIntent(
            intent_type=IntentType.FAILURE_INVESTIGATION,
            primary_objective="Investigate failed transactions",
            time_preset=RelativeTimePreset.LAST_7_DAYS,
        ),
    )
    plan_resp = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Investigate failed transactions"},
        headers=admin_headers,
    )
    wf_id = plan_resp.json()["plan"]["workflow_id"]

    # VIEWER cannot access or execute another user's workflow (horizontal isolation)
    denied = await client.post(f"/api/v1/workflows/{wf_id}/execute", headers=viewer_headers)
    assert denied.status_code == 404

    # Cross-tenant ADMIN cannot see or execute Org A workflow
    cross_exec = await client.post(f"/api/v1/workflows/{wf_id}/execute", headers=other_headers)
    assert cross_exec.status_code == 404

    # If a user's role is downgraded after planning their own workflow, execution is denied with 403 + audit log
    from uuid import UUID

    from app.models.operations import WorkflowRun

    own_wf = await db_session.get(WorkflowRun, UUID(wf_id))
    assert own_wf is not None
    own_wf.initiated_by = seed["viewer_id"]  # type: ignore[assignment]
    await db_session.commit()

    role_denied = await client.post(f"/api/v1/workflows/{wf_id}/execute", headers=viewer_headers)
    assert role_denied.status_code == 403

    audit_denied = int(
        (
            await db_session.execute(
                select(func.count(AuditLog.id)).where(
                    AuditLog.action == "workflow.execution_denied"
                )
            )
        ).scalar_one()
        or 0
    )
    assert audit_denied >= 1


@pytest.mark.asyncio
async def test_scenario_f_duplicate_and_tampered_or_expired_plan_rejected(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    seed = await _seed_execution_data(db_session)
    headers = {"Authorization": f"Bearer {make_jwt(seed['admin_id'])}"}  # type: ignore[arg-type]
    _set_fake_compile(
        client,
        CompiledIntent(
            intent_type=IntentType.REVENUE_ANALYSIS,
            primary_objective="Calculate revenue for last 7 days",
            time_preset=RelativeTimePreset.LAST_7_DAYS,
        ),
    )

    # 1. Duplicate execution without idempotency key after completion -> 409
    p1 = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Calculate revenue for last 7 days"},
        headers=headers,
    )
    wf1 = p1.json()["plan"]["workflow_id"]
    ok1 = await client.post(f"/api/v1/workflows/{wf1}/execute", headers=headers)
    assert ok1.status_code == 200
    dup1 = await client.post(f"/api/v1/workflows/{wf1}/execute", headers=headers)
    assert dup1.status_code == 409

    # 2. Tampered plan_json detected via digest -> 409 PLAN_INTEGRITY_ERROR
    p2 = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Calculate revenue for last 7 days"},
        headers=headers,
    )
    wf2 = p2.json()["plan"]["workflow_id"]
    run2 = (
        await db_session.execute(select(WorkflowRun).where(WorkflowRun.id == UUID(wf2)))
    ).scalar_one()
    tampered = dict(run2.plan_json)  # type: ignore[arg-type]
    tampered["objective"] = "Tampered objective"
    run2.plan_json = tampered
    await db_session.commit()

    tamper_resp = await client.post(f"/api/v1/workflows/{wf2}/execute", headers=headers)
    assert tamper_resp.status_code == 409
    assert tamper_resp.json()["error"]["code"] == "PLAN_INTEGRITY_ERROR"

    # 3. Expired plan -> 409 WORKFLOW_EXPIRED
    p3 = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Calculate revenue for last 7 days"},
        headers=headers,
    )
    wf3 = p3.json()["plan"]["workflow_id"]
    run3 = (
        await db_session.execute(select(WorkflowRun).where(WorkflowRun.id == UUID(wf3)))
    ).scalar_one()
    run3.expires_at = datetime.now(UTC) - timedelta(minutes=5)
    await db_session.commit()

    exp_resp = await client.post(f"/api/v1/workflows/{wf3}/execute", headers=headers)
    assert exp_resp.status_code == 409
    assert exp_resp.json()["error"]["code"] == "WORKFLOW_EXPIRED"


@pytest.mark.asyncio
async def test_scenario_g_controlled_failure_propagation_and_timeout(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    seed = await _seed_execution_data(db_session)
    headers = {"Authorization": f"Bearer {make_jwt(seed['admin_id'])}"}  # type: ignore[arg-type]

    # Compound workflow: FAILURE_INVESTIGATION + REVENUE_ANALYSIS
    _set_fake_compile(
        client,
        CompiledIntent(
            intent_type=IntentType.COMPOUND_ANALYSIS,
            primary_objective="Investigate failures and calculate revenue",
            requested_capabilities=[
                IntentType.FAILURE_INVESTIGATION,
                IntentType.REVENUE_ANALYSIS,
            ],
            time_preset=RelativeTimePreset.LAST_7_DAYS,
        ),
    )
    plan_resp = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Investigate failures and calculate revenue"},
        headers=headers,
    )
    wf_id = plan_resp.json()["plan"]["workflow_id"]

    # Inject a controlled failure in analyze_failures; calculate_revenue should still succeed,
    # compose_workspace (which depends on analyze_failures) should be skipped!
    async def _failing_analyze(_actx: ActionExecutionContext):
        raise ActionExecutionError("INJECTED_TEST_FAILURE", "Simulated gateway probe failure.")

    custom_handlers = dict(ACTION_HANDLERS)
    custom_handlers["analyze_failures"] = _failing_analyze

    from app.core.security import CurrentContext, OrgRole

    ctx = CurrentContext(
        user_id=seed["admin_id"],  # type: ignore[arg-type]
        email="exec-admin@wayfold.test",
        full_name="Exec Admin",
        organization_id=seed["org_a"].id,  # type: ignore[attr-defined]
        organization_name="Meridian Exec",
        organization_slug="meridian-exec",
        role=OrgRole.ADMIN,
    )
    executor = WorkflowExecutor(db_session, handlers=custom_handlers)
    result = await executor.execute_workflow(ctx, UUID(wf_id))

    assert result.status == "partially_completed"
    assert result.verification_status == "partial"
    step_statuses = {s.action_id: s.status for s in result.steps}
    assert step_statuses["analyze_failures"] == "failed"
    assert step_statuses["calculate_revenue"] == "succeeded"
    assert step_statuses["compose_workspace"] == "skipped"

    # Also test per-action timeout handling
    async def _slow_revenue(_actx: ActionExecutionContext):
        await asyncio.sleep(0.3)

    slow_registry = ActionRegistry(
        [
            ActionDefinition(
                action_id=a.action_id,
                name=a.name,
                description=a.description,
                allowed_roles=ALL_ROLES if a.action_id == "calculate_revenue" else a.allowed_roles,
                risk_level=a.risk_level,
                is_read_only=a.is_read_only,
                required_artifacts=a.required_artifacts,
                produced_artifacts=a.produced_artifacts,
                estimated_db_round_trips=a.estimated_db_round_trips,
                idempotent=a.idempotent,
                retry_safe=a.retry_safe,
                execution_enabled=True,
                supported_views=a.supported_views,
                timeout_seconds=0.05 if a.action_id == "calculate_revenue" else a.timeout_seconds,
            )
            for a in DEFAULT_ACTION_REGISTRY.list_all()
        ]
    )
    _set_fake_compile(
        client,
        CompiledIntent(
            intent_type=IntentType.REVENUE_ANALYSIS,
            primary_objective="Calculate revenue",
            time_preset=RelativeTimePreset.LAST_7_DAYS,
        ),
    )
    p_slow = await client.post(
        "/api/v1/intents/plan", json={"objective": "Calculate revenue"}, headers=headers
    )
    wf_slow = p_slow.json()["plan"]["workflow_id"]
    slow_handlers = dict(ACTION_HANDLERS)
    slow_handlers["calculate_revenue"] = _slow_revenue
    slow_executor = WorkflowExecutor(db_session, registry=slow_registry, handlers=slow_handlers)
    slow_res = await slow_executor.execute_workflow(ctx, UUID(wf_slow))
    assert slow_res.status == "failed"
    assert slow_res.error_code == "ACTION_TIMEOUT"
