import time
from uuid import UUID, uuid4

from app.core.security import CurrentContext
from app.db.base import utc_now
from app.schemas.intent import IntentType, NormalizedIntent, RankingMetric
from app.schemas.workflow import (
    PlanningDiagnostics,
    RiskLevel,
    WorkflowCostEstimate,
    WorkflowPlanDetail,
    WorkflowStepPlan,
)
from app.workflows.graph import GraphValidationError, validate_and_toposort
from app.workflows.optimizer import WorkflowOptimizer
from app.workflows.policies import PolicyEngine
from app.workflows.registry import DEFAULT_ACTION_REGISTRY, ActionRegistry

RISK_ORDER = {"low": 0, "medium": 1, "high": 2}


class DeterministicWorkflowPlanner:
    """Constructs, optimizes, validates, and authorizes DAG workflow plans."""

    def __init__(
        self,
        registry: ActionRegistry = DEFAULT_ACTION_REGISTRY,
        *,
        max_steps: int = 12,
        max_edges: int = 32,
    ) -> None:
        self.registry = registry
        self.max_steps = max_steps
        self.max_edges = max_edges
        self.optimizer = WorkflowOptimizer(registry)
        self.policy_engine = PolicyEngine(registry)

    def build_plan(
        self,
        intent: NormalizedIntent,
        ctx: CurrentContext,
        *,
        compiler_latency_ms: int = 0,
        provider_calls: int = 0,
        provider_model: str | None = None,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        workflow_id: UUID | None = None,
    ) -> tuple[WorkflowPlanDetail, list[str]]:
        t0 = time.perf_counter()
        raw_steps = self._expand_intent_to_steps(intent)
        if not raw_steps:
            raise GraphValidationError("Workflow plan must contain at least one executable step.")

        # Append compose_workspace as the final presentation sink
        leaf_keys = self._find_leaf_keys(raw_steps)
        compose_def = self.registry.require("compose_workspace")
        raw_steps.append(
            WorkflowStepPlan(
                step_key="compose_view",
                step_index=len(raw_steps),
                action_id=compose_def.action_id,
                action_name=compose_def.name,
                description=compose_def.description,
                parameters={"requested_output": intent.requested_output.value},
                depends_on=leaf_keys,
                input_artifacts=[],
                output_artifacts=list(compose_def.produced_artifacts),
                risk_level=compose_def.risk_level,
                is_read_only=compose_def.is_read_only,
            )
        )

        opt = self.optimizer.optimize(raw_steps)
        validated = validate_and_toposort(
            opt.steps,
            self.registry,
            max_steps=self.max_steps,
            max_edges=self.max_edges,
        )

        policy_result = self.policy_engine.evaluate_plan(ctx, validated.ordered_steps)
        final_steps: list[WorkflowStepPlan] = []
        views: list[str] = []
        max_risk: RiskLevel = "low"

        for step in validated.ordered_steps:
            action = self.registry.require(step.action_id)
            if RISK_ORDER[step.risk_level] > RISK_ORDER[max_risk]:
                max_risk = step.risk_level
            for v in action.supported_views:
                if v not in views:
                    views.append(v)

            allowed_for_step = ctx.role in action.allowed_roles
            final_steps.append(
                step.model_copy(
                    update={"planning_status": "ready" if allowed_for_step else "blocked_by_policy"}
                )
            )

        planner_latency_ms = max(1, int((time.perf_counter() - t0) * 1000))
        total_latency_ms = compiler_latency_ms + planner_latency_ms

        plan = WorkflowPlanDetail(
            workflow_id=workflow_id or uuid4(),
            plan_version="1.0",
            status="planned" if policy_result.allowed else "cancelled",
            objective=intent.primary_objective,
            normalized_intent=intent,
            organization_id=ctx.organization_id,
            initiated_by=ctx.user_id,
            authoritative_role=ctx.role,
            risk_level=max_risk,
            permission_outcome="allowed" if policy_result.allowed else "denied",
            requires_approval=policy_result.requires_approval,
            steps=final_steps,
            parallel_groups=validated.parallel_groups,
            cost_estimate=WorkflowCostEstimate(
                estimated_db_round_trips=opt.optimized_db_round_trips,
                original_action_count=opt.original_action_count,
                optimized_action_count=opt.optimized_action_count,
                eliminated_redundant_actions=opt.eliminated_redundant_actions,
                parallel_groups_count=len(validated.parallel_groups),
            ),
            presentation_views=views,
            diagnostics=PlanningDiagnostics(
                compiler_latency_ms=compiler_latency_ms,
                planner_latency_ms=planner_latency_ms,
                total_latency_ms=total_latency_ms,
                provider_calls=provider_calls,
                provider_model=provider_model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                optimization_notes=opt.notes,
            ),
            created_at=utc_now(),
        )
        return plan, list(policy_result.denied_reasons)

    def _make_step(
        self,
        key: str,
        idx: int,
        action_id: str,
        parameters: dict[str, object],
        depends_on: list[str] | None = None,
        input_artifacts: list[str] | None = None,
    ) -> WorkflowStepPlan:
        action = self.registry.require(action_id)
        return WorkflowStepPlan(
            step_key=key,
            step_index=idx,
            action_id=action.action_id,
            action_name=action.name,
            description=action.description,
            parameters=parameters,
            depends_on=depends_on or [],
            input_artifacts=input_artifacts or list(action.required_artifacts),
            output_artifacts=list(action.produced_artifacts),
            risk_level=action.risk_level,
            is_read_only=action.is_read_only,
        )

    def _expand_intent_to_steps(self, intent: NormalizedIntent) -> list[WorkflowStepPlan]:
        if intent.intent_type == IntentType.COMPOUND_ANALYSIS and not intent.sub_intents:
            raise GraphValidationError(
                "Compound analysis intent requires at least one executable sub-intent."
            )
        targets = intent.sub_intents or [intent.intent_type]
        if not targets:
            raise GraphValidationError("Workflow plan must contain at least one executable step.")
        steps: list[WorkflowStepPlan] = []
        date_params = {
            "start_date": intent.period_start.isoformat(),
            "end_date": intent.period_end.isoformat(),
        }

        for branch_idx, sub in enumerate(targets):
            prefix = f"b{branch_idx}"
            if sub == IntentType.FAILURE_INVESTIGATION:
                q_key = f"{prefix}_query_failed_tx"
                tx_params = {
                    **date_params,
                    "status": "failed",
                    **(
                        {"payment_gateway": intent.payment_gateway}
                        if intent.payment_gateway
                        else {}
                    ),
                    **({"payment_method": intent.payment_method} if intent.payment_method else {}),
                }
                steps.append(self._make_step(q_key, len(steps), "query_transactions", tx_params))
                steps.append(
                    self._make_step(
                        f"{prefix}_analyze_failures",
                        len(steps),
                        "analyze_failures",
                        {**date_params, "gateway": intent.payment_gateway},
                        depends_on=[q_key],
                    )
                )
                if intent.include_affected_customers:
                    steps.append(
                        self._make_step(
                            f"{prefix}_affected_customers",
                            len(steps),
                            "get_affected_customers",
                            {**date_params, "status": "failed"},
                            depends_on=[q_key],
                        )
                    )
            elif sub == IntentType.TRANSACTION_SEARCH:
                tx_params = {
                    **date_params,
                    **({"status": intent.transaction_status} if intent.transaction_status else {}),
                    **(
                        {"payment_gateway": intent.payment_gateway}
                        if intent.payment_gateway
                        else {}
                    ),
                    **({"payment_method": intent.payment_method} if intent.payment_method else {}),
                    **(
                        {"sort_by": "amount_cents", "sort_order": "desc"}
                        if intent.ranking_metric == RankingMetric.AMOUNT
                        else {}
                    ),
                    **({"limit": intent.ranking_limit} if intent.ranking_limit else {}),
                }
                steps.append(
                    self._make_step(
                        f"{prefix}_query_tx", len(steps), "query_transactions", tx_params
                    )
                )
            elif sub == IntentType.TRANSACTION_INSPECTION:
                steps.append(
                    self._make_step(
                        f"{prefix}_tx_detail",
                        len(steps),
                        "get_transaction_details",
                        {**date_params},
                    )
                )
            elif sub == IntentType.GATEWAY_COMPARISON:
                steps.append(
                    self._make_step(
                        f"{prefix}_compare_gateways",
                        len(steps),
                        "compare_gateways",
                        {**date_params},
                    )
                )
            elif sub in (IntentType.PRODUCT_RANKING, IntentType.PRODUCT_COMPARISON):
                rank_key = f"{prefix}_rank_products"
                rank_params = {
                    **date_params,
                    "metric": (intent.ranking_metric or RankingMetric.REVENUE).value,
                    "limit": (
                        len(intent.inherited_product_ids)
                        if intent.inherited_product_ids
                        else (intent.ranking_limit or 5)
                    ),
                    **({"category": intent.product_category} if intent.product_category else {}),
                    **(
                        {"product_ids": [str(pid) for pid in intent.inherited_product_ids]}
                        if intent.inherited_product_ids
                        else {}
                    ),
                }
                steps.append(self._make_step(rank_key, len(steps), "rank_products", rank_params))
                if sub == IntentType.PRODUCT_COMPARISON:
                    steps.append(
                        self._make_step(
                            f"{prefix}_compare_products",
                            len(steps),
                            "compare_products",
                            rank_params,
                            depends_on=[rank_key],
                        )
                    )
            elif sub == IntentType.PRODUCT_SEARCH:
                steps.append(
                    self._make_step(
                        f"{prefix}_query_products",
                        len(steps),
                        "query_products",
                        {
                            "search": intent.product_query,
                            "category": intent.product_category,
                        },
                    )
                )
            elif sub == IntentType.CUSTOMER_SEARCH:
                steps.append(
                    self._make_step(
                        f"{prefix}_query_customers",
                        len(steps),
                        "query_customers",
                        {"search": intent.customer_query},
                    )
                )
            elif sub in (IntentType.CUSTOMER_INSPECTION, IntentType.CUSTOMER_ACTIVITY_ANALYSIS):
                cust_key = f"{prefix}_cust_detail"
                steps.append(
                    self._make_step(
                        cust_key,
                        len(steps),
                        "get_customer_details",
                        {
                            "customer_id": str(intent.resolved_customer.id)
                            if intent.resolved_customer
                            else None,
                            "customer_query": intent.customer_query,
                        },
                    )
                )
                if sub == IntentType.CUSTOMER_ACTIVITY_ANALYSIS:
                    steps.append(
                        self._make_step(
                            f"{prefix}_cust_activity",
                            len(steps),
                            "analyze_customer_activity",
                            {**date_params},
                            depends_on=[cust_key],
                        )
                    )
            elif sub == IntentType.REVENUE_ANALYSIS:
                steps.append(
                    self._make_step(
                        f"{prefix}_calc_revenue",
                        len(steps),
                        "calculate_revenue",
                        {**date_params},
                    )
                )
            elif sub == IntentType.REVENUE_TREND:
                steps.append(
                    self._make_step(
                        f"{prefix}_revenue_trend",
                        len(steps),
                        "get_revenue_trend",
                        {**date_params},
                    )
                )
            elif sub == IntentType.REPORT_GENERATION:
                rev_key = f"{prefix}_calc_revenue"
                steps.append(
                    self._make_step(rev_key, len(steps), "calculate_revenue", {**date_params})
                )
                steps.append(
                    self._make_step(
                        f"{prefix}_generate_report",
                        len(steps),
                        "generate_report",
                        {
                            **date_params,
                            "report_type": intent.report_type or "revenue_summary",
                        },
                        depends_on=[rev_key],
                    )
                )
            elif sub == IntentType.REPORT_EXPORT:
                steps.append(
                    self._make_step(
                        f"{prefix}_export_report",
                        len(steps),
                        "export_report",
                        {**date_params},
                    )
                )
            else:
                raise GraphValidationError(
                    f"Unsupported or unhandled intent type for workflow planning: '{sub}'."
                )

        if not steps:
            raise GraphValidationError("Workflow plan must contain at least one executable step.")
        return steps

    @staticmethod
    def _find_leaf_keys(steps: list[WorkflowStepPlan]) -> list[str]:
        depended_on: set[str] = set()
        for s in steps:
            depended_on.update(s.depends_on)
        return [s.step_key for s in steps if s.step_key not in depended_on]
