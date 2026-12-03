from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class TransactionRecordPreview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    reference: str
    customer_id: UUID
    customer_name: str
    status: str
    amount_cents: int
    currency: str
    payment_method: str
    payment_gateway: str
    failure_code: str | None = None
    failure_reason: str | None = None
    occurred_at: datetime


class TransactionQueryResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifact_type: Literal["transaction_set"] = "transaction_set"
    total_matching: int
    returned_count: int
    total_amount_cents: int
    currency: str = "USD"
    applied_filters: dict[str, Any] = Field(default_factory=dict)
    records: list[TransactionRecordPreview] = Field(default_factory=list)


class TransactionEventPreview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    event_type: str
    gateway_status: str | None = None
    message: str
    occurred_at: datetime


class TransactionItemPreview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: UUID
    product_name: str
    sku: str
    quantity: int
    unit_price_cents: int
    total_cents: int


class TransactionDetailResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifact_type: Literal["transaction_detail"] = "transaction_detail"
    transaction_id: UUID
    reference: str
    customer_id: UUID
    customer_name: str
    status: str
    amount_cents: int
    currency: str
    payment_method: str
    payment_gateway: str
    failure_code: str | None = None
    failure_reason: str | None = None
    occurred_at: datetime
    items: list[TransactionItemPreview] = Field(default_factory=list)
    events: list[TransactionEventPreview] = Field(default_factory=list)


class FailureReasonCount(BaseModel):
    model_config = ConfigDict(extra="forbid")

    failure_code: str
    failure_reason: str
    count: int
    amount_cents: int


class GatewayFailureBreakdown(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payment_gateway: str
    total_transactions: int
    failed_transactions: int
    failure_rate_bps: int
    failed_amount_cents: int


class TemporalFailureBucket(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bucket_date: str
    failed_count: int
    failed_amount_cents: int


class FailureEvidenceEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transaction_reference: str
    payment_gateway: str
    event_type: str
    gateway_status: str | None = None
    message: str
    occurred_at: datetime


class FailureAnalysisResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifact_type: Literal["failure_analysis"] = "failure_analysis"
    total_transactions_in_scope: int
    failed_transaction_count: int
    failure_rate_bps: int
    affected_customer_count: int
    affected_amount_cents: int
    currency: str = "USD"
    top_failure_reasons: list[FailureReasonCount] = Field(default_factory=list)
    gateway_distribution: list[GatewayFailureBreakdown] = Field(default_factory=list)
    temporal_pattern: list[TemporalFailureBucket] = Field(default_factory=list)
    supporting_events: list[FailureEvidenceEvent] = Field(default_factory=list)
    observed_facts: list[str] = Field(default_factory=list)
    inferred_findings: list[str] = Field(default_factory=list)
    confidence_level: Literal["high", "medium", "low"] = "medium"
    missing_evidence: list[str] = Field(default_factory=list)
    analysis_limitations: list[str] = Field(default_factory=list)
    fallback_used: bool = False
    fallback_reason: str | None = None


class GatewayComparisonRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payment_gateway: str
    total_transactions: int
    succeeded_transactions: int
    failed_transactions: int
    success_rate_bps: int
    failure_rate_bps: int
    succeeded_volume_cents: int
    failed_volume_cents: int


class GatewayComparisonResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifact_type: Literal["gateway_comparison"] = "gateway_comparison"
    gateways: list[GatewayComparisonRow] = Field(default_factory=list)
    currency: str = "USD"


class AffectedCustomerItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_id: UUID
    customer_name: str
    company: str | None = None
    segment: str
    failed_transaction_count: int
    affected_amount_cents: int
    last_failed_at: datetime


class AffectedCustomersResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifact_type: Literal["affected_customers"] = "affected_customers"
    total_affected_customers: int
    total_affected_amount_cents: int
    currency: str = "USD"
    customers: list[AffectedCustomerItem] = Field(default_factory=list)


class CustomerRecordPreview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_id: UUID
    name: str
    company: str | None = None
    segment: str
    country: str
    status: str
    transaction_count: int
    total_spent_cents: int


class CustomerQueryResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifact_type: Literal["customer_set"] = "customer_set"
    total_matching: int
    returned_count: int
    customers: list[CustomerRecordPreview] = Field(default_factory=list)


class CustomerDetailResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifact_type: Literal["customer_detail"] = "customer_detail"
    customer_id: UUID
    name: str
    company: str | None = None
    segment: str
    country: str
    status: str
    total_transactions: int
    succeeded_transactions: int
    failed_transactions: int
    total_spent_cents: int
    currency: str = "USD"


class CustomerActivityResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifact_type: Literal["customer_activity_summary"] = "customer_activity_summary"
    customer_id: UUID
    customer_name: str
    total_transactions: int
    succeeded_transactions: int
    failed_transactions: int
    failure_rate_bps: int
    total_spent_cents: int
    average_order_cents: int
    currency: str = "USD"


class ProductRecordPreview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: UUID
    sku: str
    name: str
    category: str
    unit_price_cents: int
    currency: str
    is_active: bool
    units_sold: int
    revenue_cents: int


class ProductQueryResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifact_type: Literal["product_set"] = "product_set"
    total_matching: int
    returned_count: int
    products: list[ProductRecordPreview] = Field(default_factory=list)


class RankedProductItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rank: int
    product_id: UUID
    sku: str
    name: str
    category: str
    unit_price_cents: int
    revenue_cents: int
    units_sold: int
    transaction_count: int
    average_selling_price_cents: int
    revenue_share_bps: int


class ProductRankingResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifact_type: Literal["ranked_products"] = "ranked_products"
    ranking_metric: str
    total_period_revenue_cents: int
    currency: str = "USD"
    items: list[RankedProductItem] = Field(default_factory=list)
    missing_product_ids: list[UUID] = Field(default_factory=list)
    partial_set_warning: str | None = None


class ProductComparisonItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rank: int
    product_id: UUID
    sku: str
    name: str
    category: str
    revenue_cents: int
    units_sold: int
    transaction_count: int
    average_selling_price_cents: int
    revenue_contribution_bps: int


class ProductComparisonResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifact_type: Literal["product_comparison"] = "product_comparison"
    ranking_metric: str
    compared_count: int
    total_period_revenue_cents: int
    currency: str = "USD"
    products: list[ProductComparisonItem] = Field(default_factory=list)
    missing_product_ids: list[UUID] = Field(default_factory=list)
    partial_set_warning: str | None = None


class RevenueSummaryResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifact_type: Literal["revenue_summary"] = "revenue_summary"
    period_start: datetime
    period_end: datetime
    gross_revenue_cents: int
    refunded_cents: int
    net_revenue_cents: int
    total_transactions: int
    succeeded_transactions: int
    success_rate_bps: int
    currency: str = "USD"


class RevenueTrendPoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bucket_date: str
    revenue_cents: int
    transaction_count: int
    failed_count: int


class RevenueTrendResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifact_type: Literal["revenue_trend"] = "revenue_trend"
    period_start: datetime
    period_end: datetime
    total_revenue_cents: int
    points: list[RevenueTrendPoint] = Field(default_factory=list)


class ReportResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifact_type: Literal["report_record"] = "report_record"
    report_id: UUID
    title: str
    report_type: str
    period_start: datetime
    period_end: datetime
    net_revenue_cents: int
    total_transactions: int
    created_new: bool
    export_endpoint: str


class CsvExportResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifact_type: Literal["csv_export"] = "csv_export"
    row_count: int
    sanitized_formula_cells: int
    download_endpoint: str
    csv_preview_lines: list[str] = Field(default_factory=list)


AllowedWorkspaceComponentType = Literal[
    "kpi_summary_grid",
    "metric_cards",
    "revenue_summary",
    "transaction_status_summary",
    "transactions_table",
    "highest_value_transactions_table",
    "transaction_detail_card",
    "failure_investigation_findings",
    "failure_analysis_panel",
    "failure_reason_distribution",
    "gateway_comparison",
    "gateway_comparison_chart",
    "affected_customers_table",
    "customers_table",
    "customer_detail_card",
    "customer_activity_summary",
    "product_ranking_cards",
    "product_comparison_table",
    "product_comparison_chart",
    "products_table",
    "revenue_trend_chart",
    "report_summary_card",
    "report_download_action",
    "report_download_card",
    "evidence_panel",
    "verification_summary",
    "contextual_action_panel",
]

WorkspaceLayoutVariant = Literal[
    "investigation",
    "comparison",
    "report",
    "search",
    "customer_analysis",
    "product_analysis",
    "revenue_analysis",
    "compound_objective",
    "general_results",
]

LayoutSpan = Literal["full", "wide", "half", "third"]


class WorkspaceComponentSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    component_id: str
    component_type: AllowedWorkspaceComponentType
    title: str
    source_artifact: str
    source_step_key: str
    priority: int = 0
    layout_span: LayoutSpan = "full"
    empty_state_message: str | None = None
    evidence_refs: list[str] = Field(default_factory=list)
    config: dict[str, Any] = Field(default_factory=dict)


class ContextualActionSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action_key: str
    label: str
    description: str
    objective_template: str
    requires_approval: bool = False


class WorkspaceCompositionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0", "2.0"] = "2.0"
    artifact_type: Literal["workspace_layout"] = "workspace_layout"
    workspace_id: str | None = None
    workflow_run_id: UUID | None = None
    workspace_type: WorkspaceLayoutVariant = "general_results"
    layout_variant: WorkspaceLayoutVariant = "general_results"
    title: str = ""
    description: str = ""
    normalized_time_window: str = ""
    generated_at: datetime | None = None
    verification_status: Literal["passed", "partial", "failed", "skipped"] = "passed"
    requested_output: str
    sections: list[WorkspaceComponentSpec] = Field(default_factory=list, max_length=12)
    components: list[WorkspaceComponentSpec] = Field(default_factory=list, max_length=12)
    contextual_actions: list[ContextualActionSpec] = Field(default_factory=list, max_length=6)
    evidence_references: list[str] = Field(default_factory=list, max_length=16)
    available_artifacts: list[str] = Field(default_factory=list)
