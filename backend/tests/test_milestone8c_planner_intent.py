from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from app.core.exceptions import BadRequestError
from app.core.security import CurrentContext, OrgRole
from app.execution.context import ActionExecutionContext
from app.execution.errors import ActionExecutionError
from app.execution.handlers import handle_get_customer_details
from app.intelligence.compiler import IntentCompiler
from app.intelligence.context_resolver import TrustedWorkflowContext, apply_source_context
from app.intelligence.normalization import IntentNormalizer, resolve_time_preset
from app.intelligence.provider import IntentProvider, ProviderCompileResult
from app.models.commerce import Customer, Product
from app.models.organization import Organization
from app.schemas.intent import (
    CompiledIntent,
    IntentType,
    NormalizedIntent,
    OutputFormat,
    PlanIntentRequest,
    RankingMetric,
    RelativeTimePreset,
)
from app.schemas.workflow import WorkflowStepPlan
from app.workflows.graph import GraphValidationError, validate_and_toposort
from app.workflows.optimizer import WorkflowOptimizer
from app.workflows.planner import DeterministicWorkflowPlanner
from app.workflows.registry import DEFAULT_ACTION_REGISTRY
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession


def _make_ctx(role: OrgRole = OrgRole.ADMIN, org_id=None) -> CurrentContext:
    return CurrentContext(
        user_id=uuid4(),
        organization_id=org_id or uuid4(),
        role=role,
        email="tester@wayfold.io",
        full_name="Tester",
        organization_name="Test Org",
        organization_slug="test-org",
    )


def _make_norm(
    intent_type: IntentType,
    *,
    sub_intents: list[IntentType] | None = None,
    ranking_metric: RankingMetric | None = RankingMetric.REVENUE,
    ranking_limit: int | None = 5,
    customer_query: str | None = None,
    product_query: str | None = None,
) -> NormalizedIntent:
    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    return NormalizedIntent(
        intent_type=intent_type,
        primary_objective=f"Test objective for {intent_type.value}",
        sub_intents=sub_intents if sub_intents is not None else [intent_type],
        period_start=now - timedelta(days=7),
        period_end=now,
        time_label="Last 7 days",
        ranking_metric=ranking_metric,
        ranking_limit=ranking_limit,
        customer_query=customer_query,
        product_query=product_query,
        requested_output=(
            OutputFormat.SUMMARY_REPORT
            if intent_type == IntentType.REPORT_GENERATION
            else OutputFormat.CSV_EXPORT
            if intent_type == IntentType.REPORT_EXPORT
            else OutputFormat.WORKSPACE_VIEW
        ),
        report_type="revenue_summary" if intent_type == IntentType.REPORT_GENERATION else None,
    )


class _SpyProvider(IntentProvider):
    def __init__(self, intent: CompiledIntent | None = None) -> None:
        self.calls = 0
        self.last_objective: str | None = None
        self.intent = intent or CompiledIntent(
            intent_type=IntentType.REVENUE_ANALYSIS,
            primary_objective="Show revenue last 7 days",
            time_preset=RelativeTimePreset.LAST_7_DAYS,
        )

    async def compile_intent(self, objective: str) -> ProviderCompileResult:
        self.calls += 1
        self.last_objective = objective
        return ProviderCompileResult(intent=self.intent, provider_model="spy-mock", latency_ms=1)


# ---------------------------------------------------------------------------
# WF-07: Planner & Optimizer Correctness
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("intent_type", "expected_actions"),
    [
        (IntentType.TRANSACTION_SEARCH, {"query_transactions", "compose_workspace"}),
        (IntentType.TRANSACTION_INSPECTION, {"get_transaction_details", "compose_workspace"}),
        (
            IntentType.FAILURE_INVESTIGATION,
            {"query_transactions", "analyze_failures", "compose_workspace"},
        ),
        (IntentType.GATEWAY_COMPARISON, {"compare_gateways", "compose_workspace"}),
        (IntentType.CUSTOMER_SEARCH, {"query_customers", "compose_workspace"}),
        (IntentType.CUSTOMER_INSPECTION, {"get_customer_details", "compose_workspace"}),
        (
            IntentType.CUSTOMER_ACTIVITY_ANALYSIS,
            {"get_customer_details", "analyze_customer_activity", "compose_workspace"},
        ),
        (IntentType.PRODUCT_SEARCH, {"query_products", "compose_workspace"}),
        (IntentType.PRODUCT_RANKING, {"rank_products", "compose_workspace"}),
        (
            IntentType.PRODUCT_COMPARISON,
            {"rank_products", "compare_products", "compose_workspace"},
        ),
        (IntentType.REVENUE_ANALYSIS, {"calculate_revenue", "compose_workspace"}),
        (IntentType.REVENUE_TREND, {"get_revenue_trend", "compose_workspace"}),
        (
            IntentType.REPORT_GENERATION,
            {"calculate_revenue", "generate_report", "compose_workspace"},
        ),
        (IntentType.REPORT_EXPORT, {"export_report", "compose_workspace"}),
    ],
)
def test_wf07_all_executable_intent_paths(
    intent_type: IntentType,
    expected_actions: set[str],
) -> None:
    planner = DeterministicWorkflowPlanner()
    plan, denied = planner.build_plan(_make_norm(intent_type), _make_ctx(OrgRole.ADMIN))
    assert not denied
    assert plan.permission_outcome == "allowed"
    assert {s.action_id for s in plan.steps} == expected_actions
    if intent_type == IntentType.REPORT_GENERATION:
        assert plan.requires_approval is True


@pytest.mark.parametrize(
    ("intent_type", "sub_intents"),
    [
        (IntentType.UNSUPPORTED, [IntentType.UNSUPPORTED]),
        (IntentType.CLARIFICATION_REQUIRED, [IntentType.CLARIFICATION_REQUIRED]),
        (IntentType.COMPOUND_ANALYSIS, []),
    ],
)
def test_wf07_unsupported_and_unhandled_intents_rejected_without_revenue_fallback(
    intent_type: IntentType,
    sub_intents: list[IntentType],
) -> None:
    planner = DeterministicWorkflowPlanner()
    norm = _make_norm(intent_type, sub_intents=sub_intents)
    with pytest.raises(GraphValidationError):
        planner.build_plan(norm, _make_ctx(OrgRole.ADMIN))


def test_wf07_empty_and_cyclic_plans_rejected() -> None:
    optimizer = WorkflowOptimizer(DEFAULT_ACTION_REGISTRY)
    with pytest.raises(GraphValidationError):
        optimizer.optimize([])
    with pytest.raises(GraphValidationError):
        validate_and_toposort([], DEFAULT_ACTION_REGISTRY)

    cyclic = [
        WorkflowStepPlan(
            step_key="a",
            step_index=0,
            action_id="calculate_revenue",
            action_name="Calculate Revenue",
            description="rev",
            parameters={},
            depends_on=["b"],
            input_artifacts=[],
            output_artifacts=["revenue_summary"],
            risk_level="low",
            is_read_only=True,
        ),
        WorkflowStepPlan(
            step_key="b",
            step_index=1,
            action_id="get_revenue_trend",
            action_name="Revenue Trend",
            description="trend",
            parameters={},
            depends_on=["a"],
            input_artifacts=[],
            output_artifacts=["revenue_trend"],
            risk_level="low",
            is_read_only=True,
        ),
    ]
    with pytest.raises(GraphValidationError, match="cycle"):
        optimizer.optimize(cyclic)


def test_wf07_optimizer_handles_non_topological_input_and_preserves_mutations() -> None:
    optimizer = WorkflowOptimizer(DEFAULT_ACTION_REGISTRY)
    # Child step 'b1_generate' appears BEFORE duplicate read-only parents 'p1' and 'p2'
    steps = [
        WorkflowStepPlan(
            step_key="b1_generate",
            step_index=0,
            action_id="generate_report",
            action_name="Generate Report",
            description="mutating report",
            parameters={"report_type": "revenue_summary"},
            depends_on=["p2"],
            input_artifacts=["revenue_summary"],
            output_artifacts=["report_artifact"],
            risk_level="high",
            is_read_only=False,
        ),
        WorkflowStepPlan(
            step_key="b2_generate",
            step_index=1,
            action_id="generate_report",
            action_name="Generate Report",
            description="second mutating report must not merge",
            parameters={"report_type": "revenue_summary"},
            depends_on=["p1"],
            input_artifacts=["revenue_summary"],
            output_artifacts=["report_artifact"],
            risk_level="high",
            is_read_only=False,
        ),
        WorkflowStepPlan(
            step_key="p1",
            step_index=2,
            action_id="calculate_revenue",
            action_name="Calculate Revenue",
            description="rev1",
            parameters={"start_date": "2026-11-24", "end_date": "2026-12-01"},
            depends_on=[],
            input_artifacts=[],
            output_artifacts=["revenue_summary"],
            risk_level="low",
            is_read_only=True,
        ),
        WorkflowStepPlan(
            step_key="p2",
            step_index=3,
            action_id="calculate_revenue",
            action_name="Calculate Revenue",
            description="rev2 duplicate",
            parameters={"start_date": "2026-11-24", "end_date": "2026-12-01"},
            depends_on=[],
            input_artifacts=[],
            output_artifacts=["revenue_summary"],
            risk_level="low",
            is_read_only=True,
        ),
    ]

    result = optimizer.optimize(steps)
    assert result.eliminated_redundant_actions == 1
    kept_keys = [s.step_key for s in result.steps]
    assert kept_keys == ["p1", "b2_generate", "b1_generate"]
    gen1 = next(s for s in result.steps if s.step_key == "b1_generate")
    gen2 = next(s for s in result.steps if s.step_key == "b2_generate")
    # p2 was merged into p1, so b1_generate must depend on p1 now
    assert gen1.depends_on == ["p1"]
    assert gen2.depends_on == ["p1"]


def test_wf07_planner_preserves_approval_and_deterministic_output() -> None:
    planner = DeterministicWorkflowPlanner()
    norm = _make_norm(
        IntentType.COMPOUND_ANALYSIS,
        sub_intents=[IntentType.REVENUE_ANALYSIS, IntentType.REPORT_GENERATION],
    )
    plan_a, _ = planner.build_plan(norm, _make_ctx(OrgRole.ADMIN))
    plan_b, _ = planner.build_plan(norm, _make_ctx(OrgRole.ADMIN))
    assert plan_a.requires_approval is True
    assert [s.step_key for s in plan_a.steps] == [s.step_key for s in plan_b.steps]
    # Duplicate calculate_revenue from REVENUE_ANALYSIS + REPORT_GENERATION merged
    assert plan_a.cost_estimate.eliminated_redundant_actions == 1


# ---------------------------------------------------------------------------
# WF-08: Intent Normalization, Clarification & Entity Resolution
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_wf08_empty_and_whitespace_objectives_rejected_before_provider() -> None:
    with pytest.raises(ValidationError):
        PlanIntentRequest(objective="")
    with pytest.raises(ValidationError):
        PlanIntentRequest(objective="     ")

    valid_req = PlanIntentRequest(objective="   Show revenue last 7 days   ")
    assert valid_req.objective == "Show revenue last 7 days"

    spy = _SpyProvider()
    mock_session = MagicMock(spec=AsyncSession)
    compiler = IntentCompiler(spy, IntentNormalizer(mock_session))

    with pytest.raises(BadRequestError):
        await compiler.compile_and_normalize("   \t\n  ", uuid4())
    assert spy.calls == 0

    res = await compiler.compile_and_normalize("  Show revenue last 7 days  ", uuid4())
    assert spy.calls == 1
    assert spy.last_objective == "Show revenue last 7 days"
    assert res.normalization.status == "normalized"


@pytest.mark.asyncio
async def test_wf08_compound_missing_ranking_metric_triggers_clarification() -> None:
    mock_session = MagicMock(spec=AsyncSession)
    normalizer = IntentNormalizer(mock_session)
    compiled = CompiledIntent(
        intent_type=IntentType.COMPOUND_ANALYSIS,
        primary_objective="Investigate failures and compare products",
        requested_capabilities=[IntentType.FAILURE_INVESTIGATION, IntentType.PRODUCT_COMPARISON],
        time_preset=RelativeTimePreset.LAST_7_DAYS,
        ranking_metric=None,
    )
    res = await normalizer.normalize(compiled, uuid4())
    assert res.status == "clarification_required"
    assert res.missing_field == "ranking_metric"

    spy = _SpyProvider(compiled)
    compiler = IntentCompiler(spy, normalizer)
    clarified = await compiler.apply_clarification(compiled, "ranking_metric", "revenue", uuid4())
    assert clarified.status == "normalized"
    assert clarified.intent is not None
    assert clarified.intent.intent_type == IntentType.COMPOUND_ANALYSIS
    assert clarified.intent.ranking_metric == RankingMetric.REVENUE


def test_wf08_explicit_and_relative_date_validation() -> None:
    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)

    # Missing explicit start date
    with pytest.raises(BadRequestError):
        resolve_time_preset(RelativeTimePreset.EXPLICIT, None, "2026-11-30", now)

    # Missing explicit end date
    with pytest.raises(BadRequestError):
        resolve_time_preset(RelativeTimePreset.EXPLICIT, "2026-11-01", None, now)

    # Invalid ordering
    with pytest.raises(BadRequestError):
        resolve_time_preset(RelativeTimePreset.EXPLICIT, "2026-11-20", "2026-11-10", now)

    # Valid explicit range
    start, end, label = resolve_time_preset(
        RelativeTimePreset.EXPLICIT, "2026-11-01", "2026-11-10", now
    )
    assert start == datetime(2026, 11, 1, 0, 0, 0, tzinfo=UTC)
    assert end == datetime(2026, 11, 10, 23, 59, 59, 999999, tzinfo=UTC)
    assert label == "2026-11-01 to 2026-11-10"

    # Valid relative range
    r_start, r_end, r_label = resolve_time_preset(RelativeTimePreset.LAST_7_DAYS, None, None, now)
    assert r_start == now - timedelta(days=7)
    assert r_end == now
    assert r_label == "Last 7 days"


@pytest.mark.asyncio
async def test_wf08_entity_resolution_unknown_ambiguous_valid_and_handler_guard(
    db_session: AsyncSession,
) -> None:
    org_id = uuid4()
    db_session.add(Organization(id=org_id, name="Test Org WF08", slug=f"wf08-{org_id.hex[:8]}"))
    c1 = Customer(
        id=uuid4(),
        organization_id=org_id,
        name="Alex Mercer",
        email="alex.mercer@example.com",
        company="Mercer Corp",
        segment="enterprise",
        country="US",
        status="active",
    )
    c2 = Customer(
        id=uuid4(),
        organization_id=org_id,
        name="Alex Rivera",
        email="alex.rivera@example.com",
        company="Rivera LLC",
        segment="mid_market",
        country="US",
        status="active",
    )
    c3 = Customer(
        id=uuid4(),
        organization_id=org_id,
        name="Priya Nair",
        email="priya@example.com",
        company="Nair Tech",
        segment="enterprise",
        country="IN",
        status="active",
    )
    p1 = Product(
        id=uuid4(),
        organization_id=org_id,
        sku="SKU-WF08-1",
        name="Compute Node Alpha",
        category="compute",
        unit_price_cents=10000,
        currency="USD",
        is_active=True,
    )
    p2 = Product(
        id=uuid4(),
        organization_id=org_id,
        sku="SKU-WF08-2",
        name="Compute Node Beta",
        category="compute",
        unit_price_cents=20000,
        currency="USD",
        is_active=True,
    )
    db_session.add_all([c1, c2, c3, p1, p2])
    await db_session.commit()

    normalizer = IntentNormalizer(db_session)

    # Unknown customer rejected instead of falling back to latest customer
    with pytest.raises(BadRequestError, match="No customer found"):
        await normalizer.normalize(
            CompiledIntent(
                intent_type=IntentType.CUSTOMER_INSPECTION,
                primary_objective="Inspect Unknown Person",
                customer_query="Nonexistent Customer XYZ",
            ),
            org_id,
        )

    # Unknown product rejected for PRODUCT_COMPARISON instead of comparing unrelated products
    with pytest.raises(BadRequestError, match="No product found"):
        await normalizer.normalize(
            CompiledIntent(
                intent_type=IntentType.PRODUCT_COMPARISON,
                primary_objective="Compare Nonexistent Widget",
                product_query="Nonexistent Widget XYZ",
                ranking_metric=RankingMetric.REVENUE,
            ),
            org_id,
        )

    # Ambiguous customer triggers clarification
    amb_cust = await normalizer.normalize(
        CompiledIntent(
            intent_type=IntentType.CUSTOMER_INSPECTION,
            primary_objective="Inspect Alex",
            customer_query="Alex",
        ),
        org_id,
    )
    assert amb_cust.status == "clarification_required"
    assert amb_cust.missing_field == "customer_id"
    assert amb_cust.choices and len(amb_cust.choices) == 2

    # Ambiguous product triggers clarification
    amb_prod = await normalizer.normalize(
        CompiledIntent(
            intent_type=IntentType.PRODUCT_COMPARISON,
            primary_objective="Compare Compute Node",
            product_query="Compute Node",
            ranking_metric=RankingMetric.REVENUE,
        ),
        org_id,
    )
    assert amb_prod.status == "clarification_required"
    assert amb_prod.missing_field == "product_id"
    assert amb_prod.choices and len(amb_prod.choices) == 2

    # Valid unique customer resolves cleanly
    ok_cust = await normalizer.normalize(
        CompiledIntent(
            intent_type=IntentType.CUSTOMER_INSPECTION,
            primary_objective="Inspect Priya Nair",
            customer_query="Priya Nair",
        ),
        org_id,
    )
    assert ok_cust.status == "normalized"
    assert ok_cust.intent is not None
    assert ok_cust.intent.resolved_customer is not None
    assert ok_cust.intent.resolved_customer.id == c3.id

    # Execution handler must not fall back to latest customer when customer_id is missing
    actx = ActionExecutionContext(
        session=db_session,
        user_ctx=_make_ctx(OrgRole.ADMIN, org_id=org_id),
        workflow_id=uuid4(),
        step_key="b0_cust_detail",
        parameters={"customer_id": None, "customer_query": "Nonexistent Customer XYZ"},
        upstream_artifacts={},
    )
    with pytest.raises(ActionExecutionError) as exc_info:
        await handle_get_customer_details(actx)
    assert exc_info.value.code == "CUSTOMER_NOT_FOUND"


def test_wf08_contextual_entity_preservation_and_malformed_ai_output() -> None:
    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    pid1, pid2 = uuid4(), uuid4()
    source_ctx = TrustedWorkflowContext(
        source_workflow_id=uuid4(),
        source_intent_type=IntentType.PRODUCT_RANKING,
        source_objective="Top 2 products",
        source_status="completed",
        period_start=now - timedelta(days=30),
        period_end=now,
        time_label="Last 30 days",
        product_ids=(str(pid1), str(pid2)),
        product_labels=("Alpha", "Beta"),
    )
    norm = _make_norm(
        IntentType.PRODUCT_COMPARISON,
        product_query="these exact same products",
    )
    from app.intelligence.normalization import NormalizationResult

    out_norm, provenance = apply_source_context(
        NormalizationResult(status="normalized", intent=norm),
        "Compare these exact same products by revenue",
        CompiledIntent(
            intent_type=IntentType.PRODUCT_COMPARISON,
            primary_objective="Compare these exact same products by revenue",
            product_query="these exact same products",
            ranking_metric=RankingMetric.REVENUE,
        ),
        source_ctx,
    )
    assert out_norm.status == "normalized"
    assert out_norm.intent is not None
    assert out_norm.intent.inherited_product_ids == [pid1, pid2]
    assert any(p.field == "products" for p in provenance)

    # Malformed AI output rejected deterministically
    with pytest.raises(ValidationError):
        CompiledIntent.model_validate(
            {
                "intent_type": "REVENUE_ANALYSIS",
                "primary_objective": "   ",
            }
        )
    with pytest.raises(ValidationError):
        CompiledIntent.model_validate(
            {
                "intent_type": "REVENUE_ANALYSIS",
                "primary_objective": "Valid objective",
                "unexpected_ai_field": "bad",
            }
        )
