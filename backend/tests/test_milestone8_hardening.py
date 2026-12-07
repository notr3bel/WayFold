from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from app.core.security import CurrentContext, OrgRole
from app.db.session import get_db_session
from app.execution.context import ActionExecutionContext
from app.execution.handlers import handle_compare_products, handle_rank_products
from app.execution.integrity import compute_plan_digest
from app.execution.verifier import verify_action_output
from app.intelligence.context_resolver import (
    TrustedWorkflowContext,
    apply_source_context,
    load_trusted_source_context,
)
from app.intelligence.normalization import NormalizationResult
from app.main import create_app
from app.models.commerce import Customer, Product, Transaction, TransactionItem
from app.models.operations import AuditLog, WorkflowRun, WorkflowStep
from app.models.organization import OrganizationMembership, Profile
from app.repositories.workflow_repository import WorkflowRepository
from app.schemas.artifacts import (
    ProductComparisonItem,
    ProductComparisonResult,
    ProductRankingResult,
    RankedProductItem,
)
from app.schemas.intent import (
    CompiledIntent,
    IntentType,
    NormalizedIntent,
    OutputFormat,
    RankingMetric,
    RelativeTimePreset,
)
from app.services.audit_service import AuditService
from app.workflows.planner import DeterministicWorkflowPlanner
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from tests.conftest import make_jwt


def _make_norm(
    *,
    intent_type: IntentType = IntentType.PRODUCT_COMPARISON,
    sub_intents: list[IntentType] | None = None,
    ranking_limit: int | None = 3,
    product_query: str | None = None,
    time_label: str = "Last 7 days",
) -> NormalizationResult:
    now = datetime.now(UTC)
    return NormalizationResult(
        status="normalized",
        intent=NormalizedIntent(
            intent_type=intent_type,
            sub_intents=sub_intents or [],
            primary_objective="Compare products",
            period_start=now - timedelta(days=7),
            period_end=now,
            time_label=time_label,
            ranking_metric=RankingMetric.REVENUE,
            ranking_limit=ranking_limit,
            product_query=product_query,
            requested_output=OutputFormat.WORKSPACE_VIEW,
        ),
    )


def _make_source_context(product_ids: list[str]) -> TrustedWorkflowContext:
    now = datetime.now(UTC)
    return TrustedWorkflowContext(
        source_workflow_id=uuid4(),
        source_intent_type=IntentType.PRODUCT_COMPARISON,
        source_objective="Compare the top three products by revenue.",
        source_status="completed",
        period_start=now - timedelta(days=30),
        period_end=now,
        time_label="Last 30 days",
        product_ids=tuple(product_ids),
        product_labels=tuple(f"Product {i + 1}" for i in range(len(product_ids))),
    )


@pytest.mark.parametrize(
    "objective",
    [
        "Compare these products by revenue over the last 7 days.",
        "Compare those products by revenue over the last 7 days.",
        "Compare the same products by revenue over the last 7 days.",
        "Compare these same products by revenue over the last 7 days.",
        "Compare these three products by revenue over the last 7 days.",
        "Compare these exact same three products by revenue over the last 7 days.",
        "Compare those exact same products by revenue over the last 7 days.",
        "Compare the same 3 products by revenue over the last 7 days.",
        "Compare the exact same three products by revenue over the last 7 days.",
    ],
)
def test_wf01_contextual_product_phrase_variants(objective: str) -> None:
    pids = [str(uuid4()), str(uuid4()), str(uuid4())]
    src = _make_source_context(pids)
    norm = _make_norm(ranking_limit=None)
    compiled = CompiledIntent(
        intent_type=IntentType.PRODUCT_COMPARISON,
        primary_objective=objective,
        time_preset=RelativeTimePreset.LAST_7_DAYS,
        ranking_metric=RankingMetric.REVENUE,
        ranking_limit=None,
    )

    resolved, provenance = apply_source_context(norm, objective, compiled, src)
    assert resolved.status == "normalized"
    assert resolved.intent is not None
    assert [str(p) for p in resolved.intent.inherited_product_ids] == pids
    assert resolved.intent.ranking_limit == 3
    assert any(p.field == "products" and p.source == "inherited" for p in provenance)


def test_wf01_gemini_contextual_product_query_does_not_suppress_inheritance() -> None:
    pids = [str(uuid4()), str(uuid4()), str(uuid4())]
    src = _make_source_context(pids)
    objective = "Compare these exact same three products by revenue over the last 7 days."
    norm = _make_norm(ranking_limit=None, product_query="these exact same three products")
    compiled = CompiledIntent(
        intent_type=IntentType.PRODUCT_COMPARISON,
        primary_objective=objective,
        time_preset=RelativeTimePreset.LAST_7_DAYS,
        ranking_metric=RankingMetric.REVENUE,
        product_query="these exact same three products",
    )

    resolved, _ = apply_source_context(norm, objective, compiled, src)
    assert resolved.status == "normalized"
    assert resolved.intent is not None
    assert [str(p) for p in resolved.intent.inherited_product_ids] == pids
    assert resolved.intent.ranking_limit == 3


def test_wf01_compound_intent_inherits_product_ids_and_planner_preserves_limit() -> None:
    pids = [str(uuid4()), str(uuid4()), str(uuid4())]
    src = _make_source_context(pids)
    objective = (
        "Compare these exact same three products and show total revenue over the last 7 days."
    )
    norm = _make_norm(
        intent_type=IntentType.COMPOUND_ANALYSIS,
        sub_intents=[IntentType.PRODUCT_COMPARISON, IntentType.REVENUE_ANALYSIS],
        ranking_limit=None,
    )
    compiled = CompiledIntent(
        intent_type=IntentType.COMPOUND_ANALYSIS,
        primary_objective=objective,
        time_preset=RelativeTimePreset.LAST_7_DAYS,
        ranking_metric=RankingMetric.REVENUE,
        requested_capabilities=[IntentType.PRODUCT_COMPARISON, IntentType.REVENUE_ANALYSIS],
    )

    resolved, _ = apply_source_context(norm, objective, compiled, src)
    assert resolved.status == "normalized"
    assert resolved.intent is not None
    assert [str(p) for p in resolved.intent.inherited_product_ids] == pids

    # Even if ranking_limit were altered, planner locks limit to len(inherited_product_ids)
    altered = resolved.intent.model_copy(update={"ranking_limit": 5})
    planner = DeterministicWorkflowPlanner()
    ctx = CurrentContext(
        user_id=uuid4(),
        email="admin@alpha.test",
        full_name="Alice Admin",
        organization_id=uuid4(),
        organization_name="Org Alpha",
        organization_slug="org-alpha",
        role=OrgRole.ADMIN,
    )
    plan, _ = planner.build_plan(altered, ctx)
    rank_step = next(s for s in plan.steps if s.action_id == "rank_products")
    assert rank_step.parameters["product_ids"] == pids
    assert rank_step.parameters["limit"] == 3


def test_wf01_explicit_fresh_ranking_and_explicit_product_selection_do_not_inherit() -> None:
    pids = [str(uuid4()), str(uuid4()), str(uuid4())]
    src = _make_source_context(pids)

    fresh_obj = "Compare the top three products by revenue over the last 7 days."
    fresh_norm = _make_norm(ranking_limit=3)
    fresh_compiled = CompiledIntent(
        intent_type=IntentType.PRODUCT_RANKING,
        primary_objective=fresh_obj,
        time_preset=RelativeTimePreset.LAST_7_DAYS,
        ranking_metric=RankingMetric.REVENUE,
        ranking_limit=3,
    )
    res1, _ = apply_source_context(fresh_norm, fresh_obj, fresh_compiled, src)
    assert res1.intent is not None
    assert res1.intent.inherited_product_ids == []

    explicit_obj = "Compare these products: Compute Module 46 and Security Module 32."
    explicit_norm = _make_norm(ranking_limit=2, product_query="Compute Module 46")
    explicit_compiled = CompiledIntent(
        intent_type=IntentType.PRODUCT_COMPARISON,
        primary_objective=explicit_obj,
        product_query="Compute Module 46",
        ranking_limit=2,
    )
    res2, _ = apply_source_context(explicit_norm, explicit_obj, explicit_compiled, src)
    assert res2.intent is not None
    assert res2.intent.inherited_product_ids == []


def test_wf01_missing_source_context_rejects_contextual_product_ref() -> None:
    objective = "Compare these exact same three products by revenue over the last 7 days."
    norm = _make_norm(ranking_limit=None)
    compiled = CompiledIntent(
        intent_type=IntentType.PRODUCT_COMPARISON,
        primary_objective=objective,
        time_preset=RelativeTimePreset.LAST_7_DAYS,
    )
    res, _ = apply_source_context(norm, objective, compiled, None)
    assert res.status == "unsupported"


@pytest.mark.asyncio
async def test_wf01_unauthorized_source_context_and_zero_revenue_preservation(
    db_session: AsyncSession,
    seeded_context: dict[str, object],
) -> None:
    org_a = seeded_context["org_a"]
    org_b = seeded_context["org_b"]
    admin_id = seeded_context["admin_id"]
    other_org_user_id = seeded_context["other_org_user_id"]
    now = datetime.now(UTC)

    # Seed 4 products in Org A: P1, P2, P3 have sales in 30d; in last 7d P3 has $0 and P4 surges!
    cust = Customer(
        id=uuid4(),
        organization_id=org_a.id,
        name="Alpha Cust",
        email="cust@alpha.test",
        segment="enterprise",
        created_at=now - timedelta(days=40),
    )
    p1 = Product(
        id=uuid4(),
        organization_id=org_a.id,
        sku="SKU-1",
        name="Prod 1",
        category="cloud",
        unit_price_cents=10000,
    )
    p2 = Product(
        id=uuid4(),
        organization_id=org_a.id,
        sku="SKU-2",
        name="Prod 2",
        category="cloud",
        unit_price_cents=8000,
    )
    p3 = Product(
        id=uuid4(),
        organization_id=org_a.id,
        sku="SKU-3",
        name="Prod 3",
        category="cloud",
        unit_price_cents=6000,
    )
    p4 = Product(
        id=uuid4(),
        organization_id=org_a.id,
        sku="SKU-4",
        name="Prod 4",
        category="cloud",
        unit_price_cents=9000,
    )
    db_session.add_all([cust, p1, p2, p3, p4])

    # Old window (20 days ago): P1 ($300), P2 ($240), P3 ($180) are top 3
    tx_old = Transaction(
        id=uuid4(),
        organization_id=org_a.id,
        customer_id=cust.id,
        reference="TX-OLD",
        status="succeeded",
        payment_gateway="StripeCore",
        payment_method="card",
        amount_cents=72000,
        currency="USD",
        occurred_at=now - timedelta(days=20),
    )
    # Recent 7d window (2 days ago): P1 ($100), P2 ($80), P4 ($500), P3 ($0!)
    tx_new = Transaction(
        id=uuid4(),
        organization_id=org_a.id,
        customer_id=cust.id,
        reference="TX-NEW",
        status="succeeded",
        payment_gateway="StripeCore",
        payment_method="card",
        amount_cents=68000,
        currency="USD",
        occurred_at=now - timedelta(days=2),
    )
    db_session.add_all([tx_old, tx_new])
    db_session.add_all(
        [
            TransactionItem(
                id=uuid4(),
                organization_id=org_a.id,
                transaction_id=tx_old.id,
                product_id=p1.id,
                quantity=3,
                unit_price_cents=10000,
                total_cents=30000,
            ),
            TransactionItem(
                id=uuid4(),
                organization_id=org_a.id,
                transaction_id=tx_old.id,
                product_id=p2.id,
                quantity=3,
                unit_price_cents=8000,
                total_cents=24000,
            ),
            TransactionItem(
                id=uuid4(),
                organization_id=org_a.id,
                transaction_id=tx_old.id,
                product_id=p3.id,
                quantity=3,
                unit_price_cents=6000,
                total_cents=18000,
            ),
            TransactionItem(
                id=uuid4(),
                organization_id=org_a.id,
                transaction_id=tx_new.id,
                product_id=p1.id,
                quantity=1,
                unit_price_cents=10000,
                total_cents=10000,
            ),
            TransactionItem(
                id=uuid4(),
                organization_id=org_a.id,
                transaction_id=tx_new.id,
                product_id=p2.id,
                quantity=1,
                unit_price_cents=8000,
                total_cents=8000,
            ),
            TransactionItem(
                id=uuid4(),
                organization_id=org_a.id,
                transaction_id=tx_new.id,
                product_id=p4.id,
                quantity=5,
                unit_price_cents=10000,
                total_cents=50000,
            ),
        ]
    )

    # Unauthorized source workflow check (Org B user cannot load Org A workflow)
    wf_id = uuid4()
    admin_ctx = CurrentContext(
        user_id=admin_id,
        email="admin@alpha.test",
        full_name="Alice Admin",
        organization_id=org_a.id,
        organization_name="Org Alpha",
        organization_slug="org-alpha",
        role=OrgRole.ADMIN,
    )
    src_plan, _ = DeterministicWorkflowPlanner().build_plan(
        NormalizedIntent(
            intent_type=IntentType.PRODUCT_COMPARISON,
            sub_intents=[],
            primary_objective="Compare the top three products by revenue.",
            period_start=now - timedelta(days=30),
            period_end=now,
            time_label="Last 30 days",
            ranking_metric=RankingMetric.REVENUE,
            ranking_limit=3,
            requested_output=OutputFormat.WORKSPACE_VIEW,
        ),
        admin_ctx,
        workflow_id=wf_id,
    )
    wf = WorkflowRun(
        id=wf_id,
        organization_id=org_a.id,
        initiated_by=admin_id,
        intent_text="Compare the top three products by revenue.",
        status="completed",
        plan_version=src_plan.plan_version,
        risk_level="low",
        action_count=len(src_plan.steps),
        planning_latency_ms=1,
        plan_digest=compute_plan_digest(src_plan),
        plan_json=src_plan.model_dump(mode="json"),
    )
    step = WorkflowStep(
        id=uuid4(),
        organization_id=org_a.id,
        workflow_run_id=wf_id,
        step_key="b0_compare_products",
        step_index=0,
        action_name="compare_products",
        status="succeeded",
        output_json={
            "products": [
                {"product_id": str(p1.id), "name": "Prod 1"},
                {"product_id": str(p2.id), "name": "Prod 2"},
                {"product_id": str(p3.id), "name": "Prod 3"},
            ]
        },
    )
    db_session.add_all([wf, step])
    await db_session.commit()

    repo = WorkflowRepository(db_session)
    beta_ctx = CurrentContext(
        user_id=other_org_user_id,
        email="ops@beta.test",
        full_name="Bob Beta",
        organization_id=org_b.id,
        organization_name="Org Beta",
        organization_slug="org-beta",
        role=OrgRole.ADMIN,
    )
    from app.core.exceptions import NotFoundError

    with pytest.raises(NotFoundError):
        await load_trusted_source_context(repo, beta_ctx, wf_id)

    loaded = await load_trusted_source_context(repo, admin_ctx, wf_id)
    assert loaded.product_ids == (str(p1.id), str(p2.id), str(p3.id))

    # Execute scoped 7-day ranking & comparison: P3 must remain with $0 revenue, P4 must NOT replace P3!
    actx = ActionExecutionContext(
        session=db_session,
        user_ctx=admin_ctx,
        workflow_id=uuid4(),
        step_key="b0_rank_products",
        parameters={
            "start_date": (now - timedelta(days=7)).isoformat(),
            "end_date": now.isoformat(),
            "metric": "revenue",
            "limit": 3,
            "product_ids": [str(p1.id), str(p2.id), str(p3.id)],
        },
        upstream_artifacts={},
    )
    ranked = await handle_rank_products(actx)
    assert [i.product_id for i in ranked.items] == [p1.id, p2.id, p3.id]
    assert ranked.items[2].revenue_cents == 0
    assert p4.id not in {i.product_id for i in ranked.items}

    v_rank = await verify_action_output("rank_products", ranked, actx)
    assert v_rank.passed is True

    comp_actx = ActionExecutionContext(
        session=db_session,
        user_ctx=admin_ctx,
        workflow_id=actx.workflow_id,
        step_key="b0_compare_products",
        parameters=actx.parameters,
        upstream_artifacts={"ranked_products": ranked},
    )
    compared = await handle_compare_products(comp_actx)
    assert [p.product_id for p in compared.products] == [p1.id, p2.id, p3.id]
    v_comp = await verify_action_output("compare_products", compared, comp_actx)
    assert v_comp.passed is True

    # Verifier rejects substituted product ID
    bad_sub = ProductComparisonResult(
        ranking_metric="revenue",
        compared_count=3,
        total_period_revenue_cents=68000,
        products=[
            compared.products[0],
            compared.products[1],
            ProductComparisonItem(
                rank=3,
                product_id=p4.id,
                sku="SKU-4",
                name="Prod 4",
                category="cloud",
                revenue_cents=50000,
                units_sold=5,
                transaction_count=1,
                average_selling_price_cents=10000,
                revenue_contribution_bps=7352,
            ),
        ],
    )
    v_sub = await verify_action_output("compare_products", bad_sub, comp_actx)
    assert v_sub.passed is False
    assert "substituted" in (v_sub.failure_reason or "").lower()

    # Verifier rejects duplicate product IDs
    bad_dup = ProductRankingResult(
        ranking_metric="revenue",
        total_period_revenue_cents=68000,
        items=[
            ranked.items[0],
            RankedProductItem(
                rank=2,
                product_id=p1.id,
                sku="SKU-1",
                name="Prod 1",
                category="cloud",
                unit_price_cents=10000,
                revenue_cents=10000,
                units_sold=1,
                transaction_count=1,
                average_selling_price_cents=10000,
                revenue_share_bps=1470,
            ),
        ],
    )
    v_dup = await verify_action_output("rank_products", bad_dup, actx)
    assert v_dup.passed is False
    assert "duplicate" in (v_dup.failure_reason or "").lower()


@pytest.mark.asyncio
async def test_wf02_horizontal_workflow_authorization_for_viewer_and_other_roles(
    db_session: AsyncSession,
    seeded_context: dict[str, object],
) -> None:
    org_a = seeded_context["org_a"]
    admin_id = seeded_context["admin_id"]
    viewer_id = seeded_context["viewer_id"]
    other_org_user_id = seeded_context["other_org_user_id"]

    # Add a second VIEWER and an ANALYST in Org A
    viewer2_id = uuid4()
    analyst_id = uuid4()
    db_session.add_all(
        [
            Profile(id=viewer2_id, email="viewer2@alpha.test", full_name="Vera Viewer2"),
            Profile(id=analyst_id, email="analyst@alpha.test", full_name="Andy Analyst"),
            OrganizationMembership(
                id=uuid4(), organization_id=org_a.id, user_id=viewer2_id, role="VIEWER"
            ),
            OrganizationMembership(
                id=uuid4(), organization_id=org_a.id, user_id=analyst_id, role="ANALYST"
            ),
        ]
    )

    now = datetime.now(UTC)

    planner = DeterministicWorkflowPlanner()

    def _build_run(owner_id, email: str, role: OrgRole, status: str = "planned"):
        wf_id = uuid4()
        owner_ctx = CurrentContext(
            user_id=owner_id,
            email=email,
            full_name="Owner",
            organization_id=org_a.id,
            organization_name="Org Alpha",
            organization_slug="org-alpha",
            role=role,
        )
        norm_intent = NormalizedIntent(
            intent_type=IntentType.REVENUE_ANALYSIS,
            sub_intents=[],
            primary_objective="Calculate revenue over the last 7 days",
            period_start=now - timedelta(days=7),
            period_end=now,
            time_label="Last 7 days",
            requested_output=OutputFormat.WORKSPACE_VIEW,
        )
        plan, _ = planner.build_plan(norm_intent, owner_ctx, workflow_id=wf_id)
        run = WorkflowRun(
            id=wf_id,
            organization_id=org_a.id,
            initiated_by=owner_id,
            intent_text="Calculate revenue over the last 7 days",
            status=status,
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
                organization_id=org_a.id,
                workflow_run_id=wf_id,
                step_key=s.step_key,
                step_index=s.step_index,
                action_name=s.action_id,
                status="pending",
                input_json=s.parameters,
            )
            for s in plan.steps
        ]
        return run, steps

    admin_run, admin_steps = _build_run(admin_id, "admin@alpha.test", OrgRole.ADMIN)
    viewer1_run, viewer1_steps = _build_run(viewer_id, "viewer@alpha.test", OrgRole.VIEWER)
    db_session.add_all([admin_run, *admin_steps, viewer1_run, *viewer1_steps])
    await db_session.commit()

    app = create_app()
    app.dependency_overrides[get_db_session] = lambda: db_session

    viewer1_headers = {"Authorization": f"Bearer {make_jwt(viewer_id, email='viewer@alpha.test')}"}
    viewer2_headers = {
        "Authorization": f"Bearer {make_jwt(viewer2_id, email='viewer2@alpha.test')}"
    }
    analyst_headers = {
        "Authorization": f"Bearer {make_jwt(analyst_id, email='analyst@alpha.test')}"
    }
    beta_headers = {"Authorization": f"Bearer {make_jwt(other_org_user_id, email='ops@beta.test')}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. VIEWER cannot access/execute/stream/cancel/approve/reject/resume Admin's workflow
        for method, path in [
            ("GET", f"/api/v1/workflows/{admin_run.id}"),
            ("GET", f"/api/v1/workflows/{admin_run.id}/execution"),
            ("GET", f"/api/v1/workflows/{admin_run.id}/results"),
            ("GET", f"/api/v1/workflows/{admin_run.id}/workspace"),
            ("POST", f"/api/v1/workflows/{admin_run.id}/execute"),
            ("POST", f"/api/v1/workflows/{admin_run.id}/execute/stream"),
            ("POST", f"/api/v1/workflows/{admin_run.id}/resume"),
            ("POST", f"/api/v1/workflows/{admin_run.id}/cancel"),
            ("POST", f"/api/v1/workflows/{admin_run.id}/approve"),
            ("POST", f"/api/v1/workflows/{admin_run.id}/reject"),
        ]:
            resp = await client.request(method, path, headers=viewer1_headers)
            if path.endswith("/execute/stream"):
                assert resp.status_code == 200
                assert '"not_found"' in resp.text
                assert "workflow.step_started" not in resp.text
            else:
                assert resp.status_code == 404, f"{method} {path} returned {resp.status_code}"

        # 2. Second VIEWER in the same org cannot access/execute VIEWER1's workflow
        r_v2 = await client.get(
            f"/api/v1/workflows/{viewer1_run.id}/execution", headers=viewer2_headers
        )
        assert r_v2.status_code == 404

        # 3. Cross-tenant user cannot access/execute Org A workflow
        r_beta = await client.post(
            f"/api/v1/workflows/{viewer1_run.id}/execute", headers=beta_headers
        )
        assert r_beta.status_code == 404

        # 4. VIEWER1 retains legitimate access to their own authorized workflow
        r_own_get = await client.get(f"/api/v1/workflows/{viewer1_run.id}", headers=viewer1_headers)
        assert r_own_get.status_code == 200
        r_own_exec = await client.post(
            f"/api/v1/workflows/{viewer1_run.id}/execute", headers=viewer1_headers
        )
        assert r_own_exec.status_code == 200
        assert r_own_exec.json()["status"] == "completed"

        # 5. ANALYST in Org A can still access/execute Admin's workflow
        r_analyst = await client.post(
            f"/api/v1/workflows/{admin_run.id}/execute", headers=analyst_headers
        )
        assert r_analyst.status_code == 200
        assert r_analyst.json()["status"] == "completed"


@pytest.mark.asyncio
async def test_wf05_audit_outcome_filtering_and_pagination_beyond_500(
    db_session: AsyncSession,
    seeded_context: dict[str, object],
) -> None:
    org_a = seeded_context["org_a"]
    org_b = seeded_context["org_b"]
    admin_id = seeded_context["admin_id"]
    other_org_user_id = seeded_context["other_org_user_id"]
    now = datetime.now(UTC)

    logs: list[AuditLog] = []
    # Create 540 recent "info" records so older "failure"/"success" records sit BEYOND row 500
    for idx in range(540):
        logs.append(
            AuditLog(
                id=uuid4(),
                organization_id=org_a.id,
                actor_user_id=admin_id,
                action="workflow.plan_created",
                resource_type="workflow_run",
                resource_id=str(uuid4()),
                created_at=now - timedelta(seconds=idx),
                metadata_json={"seq": idx},
            )
        )
    # Create 25 older "failure" records beyond row 500 (at -600s..-624s)
    expected_failure_ids: list[str] = []
    for idx in range(25):
        log_id = uuid4()
        expected_failure_ids.append(str(log_id))
        logs.append(
            AuditLog(
                id=log_id,
                organization_id=org_a.id,
                actor_user_id=admin_id,
                action="workflow.execution_failed",
                resource_type="workflow_run",
                resource_id=str(uuid4()),
                created_at=now - timedelta(seconds=600 + idx),
                metadata_json={"seq": idx},
            )
        )
    # Create 5 older metadata-recovered "success" records beyond row 500
    for idx in range(5):
        logs.append(
            AuditLog(
                id=uuid4(),
                organization_id=org_a.id,
                actor_user_id=admin_id,
                action="workflow.resumed",
                resource_type="workflow_run",
                resource_id=str(uuid4()),
                created_at=now - timedelta(seconds=700 + idx),
                metadata_json={"recovered": True},
            )
        )
    # Add Org B failure record to verify tenant isolation
    logs.append(
        AuditLog(
            id=uuid4(),
            organization_id=org_b.id,
            actor_user_id=other_org_user_id,
            action="workflow.execution_failed",
            resource_type="workflow_run",
            resource_id=str(uuid4()),
            created_at=now - timedelta(seconds=10),
            metadata_json=None,
        )
    )
    db_session.add_all(logs)
    await db_session.commit()

    svc = AuditService(db_session)
    admin_ctx = CurrentContext(
        user_id=admin_id,
        email="admin@alpha.test",
        full_name="Alice Admin",
        organization_id=org_a.id,
        organization_name="Org Alpha",
        organization_slug="org-alpha",
        role=OrgRole.ADMIN,
    )

    # All 25 failure records beyond row 500 must be returned with exact total and no duplicates
    page1 = await svc.list_audit_logs(admin_ctx, page=1, page_size=10, outcome="failure")
    page2 = await svc.list_audit_logs(admin_ctx, page=2, page_size=10, outcome="failure")
    page3 = await svc.list_audit_logs(admin_ctx, page=3, page_size=10, outcome="failure")

    assert page1.total == 25
    assert len(page1.items) == 10
    assert len(page2.items) == 10
    assert len(page3.items) == 5

    collected_ids = [str(i.id) for p in (page1, page2, page3) for i in p.items]
    assert len(collected_ids) == 25
    assert len(set(collected_ids)) == 25
    assert set(collected_ids) == set(expected_failure_ids)

    # Metadata-recovered success beyond row 500
    succ = await svc.list_audit_logs(
        admin_ctx, page=1, page_size=20, outcome="success", action="resumed"
    )
    assert succ.total == 5
    assert len(succ.items) == 5
    assert all(i.outcome == "success" for i in succ.items)

    # Empty result handling
    empty = await svc.list_audit_logs(admin_ctx, page=1, page_size=20, outcome="warning")
    assert empty.total == 0
    assert empty.items == []
