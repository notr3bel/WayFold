from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from app.core.security import OrgRole
from app.schemas.artifacts import (
    AffectedCustomersResult,
    ContextualActionSpec,
    FailureAnalysisResult,
    GatewayComparisonResult,
    ProductComparisonResult,
    ProductRankingResult,
    ReportResult,
    RevenueSummaryResult,
    TransactionQueryResult,
    WorkspaceComponentSpec,
    WorkspaceCompositionResult,
    WorkspaceLayoutVariant,
)
from app.workflows.definitions import INVESTIGATION_AND_REPORT_ROLES

_INTENT_TO_LAYOUT: dict[str, WorkspaceLayoutVariant] = {
    "FAILURE_INVESTIGATION": "investigation",
    "PRODUCT_COMPARISON": "comparison",
    "PRODUCT_RANKING": "product_analysis",
    "PRODUCT_SEARCH": "product_analysis",
    "REPORT_GENERATION": "report",
    "REPORT_EXPORT": "report",
    "TRANSACTION_SEARCH": "search",
    "TRANSACTION_INSPECTION": "search",
    "GATEWAY_COMPARISON": "comparison",
    "CUSTOMER_INSPECTION": "customer_analysis",
    "CUSTOMER_ACTIVITY_ANALYSIS": "customer_analysis",
    "CUSTOMER_SEARCH": "customer_analysis",
    "REVENUE_ANALYSIS": "revenue_analysis",
    "REVENUE_TREND": "revenue_analysis",
    "COMPOUND_ANALYSIS": "compound_objective",
}


def _infer_layout_variant(
    intent_type: str, available_artifacts: set[str]
) -> WorkspaceLayoutVariant:
    if intent_type in _INTENT_TO_LAYOUT:
        return _INTENT_TO_LAYOUT[intent_type]
    if "failure_analysis" in available_artifacts:
        return "investigation"
    if "report_record" in available_artifacts:
        return "report"
    if "product_comparison" in available_artifacts or "gateway_comparison" in available_artifacts:
        return "comparison"
    if "transaction_set" in available_artifacts or "transaction_detail" in available_artifacts:
        return "search"
    if "revenue_summary" in available_artifacts or "revenue_trend" in available_artifacts:
        return "revenue_analysis"
    return "general_results"


def _build_contextual_actions(
    layout_variant: WorkspaceLayoutVariant,
    role: OrgRole,
    time_label: str,
) -> list[ContextualActionSpec]:
    window_phrase = time_label.lower() if time_label else "the last 30 days"
    can_investigate_or_report = role in INVESTIGATION_AND_REPORT_ROLES
    actions: list[ContextualActionSpec] = []

    if layout_variant == "investigation":
        if can_investigate_or_report:
            actions.append(
                ContextualActionSpec(
                    action_key="compare_gateways",
                    label="Compare payment gateways",
                    description="Benchmark success and failure rates across all payment gateways.",
                    objective_template=f"Compare payment gateway success rates for {window_phrase}",
                    requires_approval=False,
                )
            )
        actions.append(
            ContextualActionSpec(
                action_key="top_failed_tx",
                label="Highest-value failed transactions",
                description="Inspect the five largest failed transactions in the selected period.",
                objective_template=f"Show the five highest-value failed transactions over {window_phrase}",
                requires_approval=False,
            )
        )
        if can_investigate_or_report:
            actions.append(
                ContextualActionSpec(
                    action_key="generate_report_period",
                    label="Generate revenue report",
                    description="Create an approval-gated report snapshot for the same period.",
                    objective_template="Generate a revenue report for the same period",
                    requires_approval=True,
                )
            )
    elif layout_variant in ("comparison", "product_analysis"):
        actions.append(
            ContextualActionSpec(
                action_key="revenue_trend",
                label="Show revenue trends",
                description="Inspect daily settled revenue over the reporting window.",
                objective_template=f"Show revenue trend for {window_phrase}",
                requires_approval=False,
            )
        )
        if can_investigate_or_report:
            actions.append(
                ContextualActionSpec(
                    action_key="generate_report",
                    label="Generate revenue report",
                    description="Create an approval-gated report snapshot for the previous calendar month.",
                    objective_template="Generate a revenue report for the previous calendar month",
                    requires_approval=True,
                )
            )
    elif layout_variant in ("revenue_analysis", "report"):
        if can_investigate_or_report:
            actions.append(
                ContextualActionSpec(
                    action_key="compare_gateways",
                    label="Compare payment gateways",
                    description="Check gateway settlement distribution for the current month.",
                    objective_template="Compare payment gateway success rates this month",
                    requires_approval=False,
                )
            )
        actions.append(
            ContextualActionSpec(
                action_key="top_products",
                label="Compare top 3 products",
                description="Rank and compare the top three revenue-generating products.",
                objective_template="Compare the top three products by revenue over the last 30 days",
                requires_approval=False,
            )
        )
    elif layout_variant == "search":
        if can_investigate_or_report:
            actions.append(
                ContextualActionSpec(
                    action_key="investigate_failures",
                    label="Investigate failure patterns",
                    description="Analyze root-cause gateway events and affected customers.",
                    objective_template="Investigate failed transactions over the last 7 days, identify the likely cause and show affected customers",
                    requires_approval=False,
                )
            )

    return actions[:4]


def _artifact_get(art: Any, key: str, default: Any = None) -> Any:
    if isinstance(art, dict):
        return art.get(key, default)
    return getattr(art, key, default)


def compose_workspace_contract(
    *,
    workflow_id: UUID,
    objective: str,
    intent_type: str,
    time_label: str,
    role: OrgRole,
    requested_output: str,
    upstream_artifacts: Mapping[str, Any],
    verification_status: str = "passed",
) -> WorkspaceCompositionResult:
    """Deterministically compose a typed v2.0 adaptive workspace contract in O(K) time."""
    available = sorted(upstream_artifacts.keys())
    avail_set = set(available)
    layout_variant = _infer_layout_variant(intent_type, avail_set)
    sections: list[WorkspaceComponentSpec] = []
    evidence_refs: list[str] = []

    if "failure_analysis" in avail_set:
        fa = upstream_artifacts["failure_analysis"]
        failed_cnt = int(_artifact_get(fa, "failed_transaction_count", 0) or 0)
        sections.append(
            WorkspaceComponentSpec(
                component_id="sec_failure_findings",
                component_type="failure_investigation_findings",
                title="Failure Investigation Findings",
                source_artifact="failure_analysis",
                source_step_key="failure_analysis",
                priority=1,
                layout_span="full",
                empty_state_message=(
                    "No failed transactions were observed in the selected time window."
                    if failed_cnt == 0
                    else None
                ),
                evidence_refs=["failure_analysis"],
            )
        )
        sections.append(
            WorkspaceComponentSpec(
                component_id="sec_failure_reasons",
                component_type="failure_reason_distribution",
                title="Failure Reason Distribution",
                source_artifact="failure_analysis",
                source_step_key="failure_analysis",
                priority=2,
                layout_span="half",
                evidence_refs=["failure_analysis"],
            )
        )
        sections.append(
            WorkspaceComponentSpec(
                component_id="sec_failure_evidence",
                component_type="evidence_panel",
                title="Supporting Gateway Events",
                source_artifact="failure_analysis",
                source_step_key="failure_analysis",
                priority=4,
                layout_span="wide",
                evidence_refs=["failure_analysis"],
            )
        )
        evidence_refs.append("artifact:failure_analysis")

    if "report_record" in avail_set:
        sections.append(
            WorkspaceComponentSpec(
                component_id="sec_report_summary",
                component_type="report_summary_card",
                title="Persisted Report Snapshot",
                source_artifact="report_record",
                source_step_key="report_record",
                priority=0 if layout_variant == "report" else 2,
                layout_span="wide",
                evidence_refs=["report_record"],
            )
        )
        sections.append(
            WorkspaceComponentSpec(
                component_id="sec_report_download",
                component_type="report_download_action",
                title="Authorized CSV Export",
                source_artifact="report_record",
                source_step_key="report_record",
                priority=1 if layout_variant == "report" else 3,
                layout_span="third",
                evidence_refs=["report_record"],
            )
        )
        evidence_refs.append("artifact:report_record")

    if "revenue_summary" in avail_set:
        sections.append(
            WorkspaceComponentSpec(
                component_id="sec_revenue_summary",
                component_type="revenue_summary",
                title="Revenue & Settlement Summary",
                source_artifact="revenue_summary",
                source_step_key="revenue_summary",
                priority=1 if layout_variant in ("revenue_analysis", "report") else 3,
                layout_span="full",
                evidence_refs=["revenue_summary"],
            )
        )

    if "ranked_products" in avail_set:
        sections.append(
            WorkspaceComponentSpec(
                component_id="sec_product_ranking_cards",
                component_type="product_ranking_cards",
                title="Top Ranked Products",
                source_artifact="ranked_products",
                source_step_key="ranked_products",
                priority=0 if layout_variant in ("comparison", "product_analysis") else 2,
                layout_span="full",
                evidence_refs=["ranked_products"],
            )
        )

    if "product_comparison" in avail_set:
        sections.append(
            WorkspaceComponentSpec(
                component_id="sec_product_chart",
                component_type="product_comparison_chart",
                title="Product Revenue & Volume Comparison",
                source_artifact="product_comparison",
                source_step_key="product_comparison",
                priority=1,
                layout_span="wide",
                evidence_refs=["product_comparison"],
            )
        )
        sections.append(
            WorkspaceComponentSpec(
                component_id="sec_product_table",
                component_type="product_comparison_table",
                title="Product Comparative Metrics",
                source_artifact="product_comparison",
                source_step_key="product_comparison",
                priority=2,
                layout_span="full",
                evidence_refs=["product_comparison"],
            )
        )

    if "gateway_comparison" in avail_set:
        sections.append(
            WorkspaceComponentSpec(
                component_id="sec_gateway_comparison",
                component_type="gateway_comparison",
                title="Payment Gateway Performance",
                source_artifact="gateway_comparison",
                source_step_key="gateway_comparison",
                priority=1 if layout_variant == "comparison" else 3,
                layout_span="full" if layout_variant == "comparison" else "half",
                evidence_refs=["gateway_comparison"],
            )
        )

    if "revenue_trend" in avail_set:
        sections.append(
            WorkspaceComponentSpec(
                component_id="sec_revenue_trend",
                component_type="revenue_trend_chart",
                title="Settled Revenue Trend",
                source_artifact="revenue_trend",
                source_step_key="revenue_trend",
                priority=2,
                layout_span="full",
                evidence_refs=["revenue_trend"],
            )
        )

    if "affected_customers" in avail_set:
        sections.append(
            WorkspaceComponentSpec(
                component_id="sec_affected_customers",
                component_type="affected_customers_table",
                title="Affected Customers",
                source_artifact="affected_customers",
                source_step_key="affected_customers",
                priority=5,
                layout_span="full",
                empty_state_message="No affected customers were found for the selected scope.",
                evidence_refs=["affected_customers"],
            )
        )

    if "transaction_set" in avail_set:
        tx_art = upstream_artifacts["transaction_set"]
        filters = _artifact_get(tx_art, "applied_filters", {}) or {}
        is_highest_val = filters.get("sort_by") == "amount_cents"
        sections.append(
            WorkspaceComponentSpec(
                component_id="sec_transactions_table",
                component_type=(
                    "highest_value_transactions_table" if is_highest_val else "transactions_table"
                ),
                title=(
                    "Highest-Value Matching Transactions"
                    if is_highest_val
                    else "Matched Transactions"
                ),
                source_artifact="transaction_set",
                source_step_key="transaction_set",
                priority=1 if layout_variant == "search" else 6,
                layout_span="full",
                empty_state_message="No transactions matched the requested filters.",
                evidence_refs=["transaction_set"],
            )
        )

    if "transaction_detail" in avail_set:
        sections.append(
            WorkspaceComponentSpec(
                component_id="sec_transaction_detail",
                component_type="transaction_detail_card",
                title="Transaction Lifecycle Detail",
                source_artifact="transaction_detail",
                source_step_key="transaction_detail",
                priority=2,
                layout_span="full",
            )
        )

    if "customer_detail" in avail_set:
        sections.append(
            WorkspaceComponentSpec(
                component_id="sec_customer_detail",
                component_type="customer_detail_card",
                title="Customer Profile Summary",
                source_artifact="customer_detail",
                source_step_key="customer_detail",
                priority=1,
                layout_span="half",
            )
        )

    if "customer_activity_summary" in avail_set:
        sections.append(
            WorkspaceComponentSpec(
                component_id="sec_customer_activity",
                component_type="customer_activity_summary",
                title="Customer Activity & Spend Analysis",
                source_artifact="customer_activity_summary",
                source_step_key="customer_activity_summary",
                priority=2,
                layout_span="half",
            )
        )

    if "customer_set" in avail_set:
        sections.append(
            WorkspaceComponentSpec(
                component_id="sec_customers_table",
                component_type="customers_table",
                title="Customer Directory",
                source_artifact="customer_set",
                source_step_key="customer_set",
                priority=3,
                layout_span="full",
            )
        )

    if "product_set" in avail_set:
        sections.append(
            WorkspaceComponentSpec(
                component_id="sec_products_table",
                component_type="products_table",
                title="Product Catalog",
                source_artifact="product_set",
                source_step_key="product_set",
                priority=3,
                layout_span="full",
            )
        )

    if "csv_export" in avail_set and "report_record" not in avail_set:
        sections.append(
            WorkspaceComponentSpec(
                component_id="sec_csv_export",
                component_type="report_download_action",
                title="CSV Ledger Export",
                source_artifact="csv_export",
                source_step_key="csv_export",
                priority=1,
                layout_span="full",
            )
        )

    sections.sort(key=lambda s: (s.priority, s.component_id))
    bounded_sections = sections[:12]
    contextual_actions = _build_contextual_actions(layout_variant, role, time_label)

    # Touch imported artifact types for static type-checking clarity
    _ = (
        AffectedCustomersResult,
        FailureAnalysisResult,
        GatewayComparisonResult,
        ProductComparisonResult,
        ProductRankingResult,
        ReportResult,
        RevenueSummaryResult,
        TransactionQueryResult,
    )

    return WorkspaceCompositionResult(
        schema_version="2.0",
        workspace_id=f"ws-{workflow_id}",
        workflow_run_id=workflow_id,
        workspace_type=layout_variant,
        layout_variant=layout_variant,
        title=objective or "Operational Workspace",
        description=f"Composed {len(bounded_sections)} verified section(s) for {layout_variant.replace('_', ' ')}.",
        normalized_time_window=time_label or "Selected period",
        generated_at=datetime.now(UTC),
        verification_status=verification_status,  # type: ignore[arg-type]
        requested_output=requested_output,
        sections=bounded_sections,
        components=bounded_sections,
        contextual_actions=contextual_actions,
        evidence_references=evidence_refs[:16],
        available_artifacts=available,
    )
